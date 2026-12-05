"""Citirea ofertelor GRJOBRAZVY S.R.L. din API-ul public ANOFM.

Modulul poarta numele folosit de template (`anaf.py`) pentru sursa de date a
scraperului. Aici sursa este API-ul de mediere ANOFM, filtrat dupa
`employer_tax_code` (CIF). Ofertele expirate sau mai vechi de `maxAgeDays`
sunt ignorate.
"""

import html as H
import json
import re
import urllib.error
import urllib.request
from datetime import date

from .config import company_config, scraper_config

CIF = company_config["id"]
API_URL = "https://mediere.anofm.ro/api/entity/vw_public_job_posting"
JOB_PREFIX = scraper_config["jobDetailsPrefix"]
MAX_AGE = int(scraper_config["maxAgeDays"])
USER_AGENT = scraper_config["userAgent"]

# Codul COR din fata titlului ANOFM, ex. "962101 - CURIER", "962101-CURIER",
# "962101 CURIER" sau "962101. CURIER". Se elimina intotdeauna: peviitor
# publica titlul ocupatiei, nu codul de clasificare.
TITLE_CODE_RE = re.compile(r"^\s*\d{6}\s*(?:[-–—.:]\s*)?")


def clean(text):
    return H.unescape(" ".join(str(text or "").split())).strip()


def clean_title(text):
    """Titlul fara codul COR din fata (ex. "962101 - CURIER" -> "CURIER")."""
    title = clean(text)
    while True:
        stripped = TITLE_CODE_RE.sub("", title, count=1).strip()
        if stripped == title:
            return title
        if not stripped:
            return ""
        title = stripped


def _fetch_page(page):
    body = json.dumps({
        "current": page,
        "rowCount": 100,
        "sort": {"created_at": "desc"},
        "employer_tax_code": CIF,
    }).encode("utf-8")
    request = urllib.request.Request(
        API_URL,
        data=body,
        method="POST",
        headers={"Content-Type": "application/json", "User-Agent": USER_AGENT},
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.loads(response.read().decode("utf-8", "replace"))


def find_jobs():
    """Ofertele valide ale firmei.

    Ridica `RuntimeError` daca API-ul nu poate fi citit, ca apelantul sa nu
    trateze o eroare temporara drept "firma nu mai are joburi".
    """
    jobs, page, seen = [], 1, set()
    today = date.today().isoformat()
    try:
        while True:
            payload = _fetch_page(page)
            rows = payload.get("rows") or []
            for row in rows:
                published = str(row.get("created_at") or "")[:10]
                if not published:
                    continue
                try:
                    age = (date.today() - date.fromisoformat(published)).days
                except ValueError:
                    continue
                if age > MAX_AGE:
                    continue
                valid_to = str(row.get("job_expiry_date") or "")[:10]
                if valid_to and valid_to < today:
                    continue
                job_id = str(row.get("id") or "")
                title = clean_title(row.get("cor_name") or row.get("occupation"))
                if not job_id or not title or job_id in seen:
                    continue
                seen.add(job_id)
                jobs.append({
                    "title": title,
                    "url": JOB_PREFIX + job_id,
                    "date": published,
                })
            if not rows or len(seen) >= int(payload.get("total") or 0):
                break
            page += 1
    except (urllib.error.HTTPError, urllib.error.URLError, OSError, ValueError) as exc:
        raise RuntimeError(f"ANOFM indisponibil: {exc}") from exc
    return jobs
