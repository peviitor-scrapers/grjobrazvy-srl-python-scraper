"""
GRJOBRAZVY S.R.L. scraper - derived from the NOVA Power & Gas Python template.

Reads the company's open jobs from the public ANOFM mediation API (filtered by
CIF), validates the company via ANAF, and publishes jobs/company data to
peviitor.ro through the v1 API (api.peviitor.ro/v1) - no direct Solr access.
"""

import datetime
import html
import json
import pathlib
import re
import sys
import time
from datetime import date

import requests

from .api import delete_job_by_url, delete_jobs_by_cif, query_solr, upsert_company, upsert_jobs
from .company import validate_and_get_company
from .config import company_config, scraper_config
from .markdown_generator import generate_jobs_markdown

TIMEOUT = 10
ROW_COUNT = 100
HEADERS = {"User-Agent": "job_seeker_ro_spider"}

COMPANY_CIF = company_config["id"]
JOB_DETAILS_PREFIX = scraper_config["jobDetailsPrefix"]
ANOFM_API = scraper_config.get(
    "anofmApi", "https://mediere.anofm.ro/api/entity/vw_public_job_posting"
)
MAX_AGE_DAYS = int(scraper_config.get("maxAgeDays", 180))
DEFAULT_LOCATION = list(company_config["location"])

# COR code in front of an ANOFM title, e.g. "962101 - CURIER", "962101-CURIER",
# "962101 CURIER" or "962101. CURIER". Peviitor publishes the occupation, not
# the classification code.
TITLE_CODE_RE = re.compile(r"^\s*\d{6}\s*(?:[-\u2013\u2014.:]\s*)?")

COMPANY_NAME = None


def _utcnow():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def clean(fragment):
    """Collapses an HTML fragment to plain text."""
    return html.unescape(" ".join(str(fragment or "").split())).strip()


def clean_title(text):
    """Returns the title without a leading COR code ("962101 - CURIER" -> "CURIER")."""
    title = clean(text)
    while True:
        stripped = TITLE_CODE_RE.sub("", title, count=1).strip()
        if stripped == title:
            return title
        if not stripped:
            return title
        title = stripped


def fetch_page(page):
    """Fetches one ANOFM result page for the company CIF."""
    payload = {
        "current": page,
        "rowCount": ROW_COUNT,
        "sort": {"created_at": "desc"},
        "employer_tax_code": COMPANY_CIF,
    }
    res = requests.post(
        ANOFM_API,
        json=payload,
        headers={**HEADERS, "Content-Type": "application/json"},
        timeout=TIMEOUT,
    )
    if res.status_code != 200:
        raise RuntimeError(f"ANOFM error: {res.status_code} for page {page}")
    return res.json()


def find_jobs(first_page_only=False):
    """Returns the company's fresh, non-expired ANOFM jobs.

    Raises RuntimeError when the API cannot be read, so a temporary outage is
    never mistaken for "the company has no jobs" (which would delete them).
    """
    jobs = []
    seen = set()
    page = 1
    today = date.today().isoformat()

    try:
        while True:
            payload = fetch_page(page)
            rows = payload.get("rows") or []
            for row in rows:
                published = str(row.get("created_at") or "")[:10]
                if not published:
                    continue
                try:
                    age = (date.today() - date.fromisoformat(published)).days
                except ValueError:
                    continue
                if age > MAX_AGE_DAYS:
                    continue

                valid_to = str(row.get("job_expiry_date") or "")[:10]
                if valid_to and valid_to < today:
                    continue

                job_id = str(row.get("id") or "").strip()
                title = clean_title(row.get("cor_name") or row.get("occupation"))
                if not job_id or not title or job_id in seen:
                    continue
                seen.add(job_id)
                jobs.append({
                    "url": JOB_DETAILS_PREFIX + job_id,
                    "title": title,
                    "location": list(DEFAULT_LOCATION),
                    "date": published,
                })

            total = int(payload.get("total") or 0)
            if first_page_only or not rows or page * ROW_COUNT >= total:
                break
            page += 1
    except (requests.RequestException, ValueError) as exc:
        raise RuntimeError(f"ANOFM indisponibil: {exc}") from exc

    return jobs


def map_to_job_model(raw_job, cif, company_name=None, scraped_at=None):
    """Maps a raw job dict to the standardized peviitor job model."""
    job = {
        "url": raw_job["url"],
        "title": raw_job["title"],
        "company": company_name or COMPANY_NAME,
        "cif": cif,
        "date": scraped_at or _utcnow(),
        "status": "scraped",
    }
    if raw_job.get("location"):
        job["location"] = raw_job["location"]
    job["workmode"] = raw_job.get("workmode") or "on-site"
    if raw_job.get("tags"):
        job["tags"] = raw_job["tags"]
    return job


def _parse_date(value):
    if not isinstance(value, str) or "T" not in value:
        return None
    try:
        parsed = datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=datetime.timezone.utc)
    return parsed


def is_valid_job(job, now=None):
    """Checks source URL, title and date before any upload."""
    url = (job.get("url") or "").strip()
    if not url.startswith(JOB_DETAILS_PREFIX):
        return False
    if not (job.get("title") or "").strip():
        return False
    parsed = _parse_date(job.get("date") or "")
    if parsed is None:
        return False
    now = now or datetime.datetime.now(datetime.timezone.utc)
    return (now - parsed).days <= MAX_AGE_DAYS


def main(root=None):
    test_only_one_page = "--test" in sys.argv
    root = root or pathlib.Path(__file__).resolve().parents[1]
    scraped_at = _utcnow()

    print("=== Step 1: Get existing jobs from SOLR ===")
    existing_result = query_solr(COMPANY_CIF)
    existing_count = existing_result["numFound"]
    existing_urls = {
        doc.get("url")
        for doc in existing_result["docs"]
        if doc.get("url") and doc["url"].startswith(JOB_DETAILS_PREFIX)
    }
    print(f"Found {existing_count} existing jobs in SOLR ({len(existing_urls)} from ANOFM)")

    print("=== Step 2: Validate company via ANAF ===")
    validated = validate_and_get_company()
    global COMPANY_NAME
    COMPANY_NAME = validated["company"]
    if validated["status"] == "inactive":
        print("Company is INACTIVE - deleting jobs and skipping scrape.")
        try:
            delete_jobs_by_cif(validated["cif"])
            print(f"Deleted all jobs for CIF {validated['cif']}")
        except Exception as del_err:
            print(f"Failed to delete jobs for CIF {validated['cif']}: {del_err}")
        return

    try:
        upsert_company({
            "id": validated["cif"],
            "company": validated["company"],
            "brand": company_config.get("brand"),
            "status": "activ",
            "location": DEFAULT_LOCATION,
            "website": company_config.get("website"),
            "career": company_config.get("career"),
            "scraperFile": company_config.get("scraperFile"),
            "lastScraped": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d"),
        })
    except Exception as err:
        print(f"Note: Could not upsert company: {err}")

    raw_jobs = find_jobs(first_page_only=test_only_one_page)
    scraped_count = len(raw_jobs)
    print(f"Jobs scraped from ANOFM: {scraped_count}")

    jobs = [map_to_job_model(job, validated["cif"], scraped_at=scraped_at) for job in raw_jobs]
    valid_jobs = [job for job in jobs if is_valid_job(job)]
    rejected = len(jobs) - len(valid_jobs)
    if rejected:
        print(f"Rejected {rejected} job(s) before upload (source/title/date check)")

    if jobs and not valid_jobs:
        print("No valid jobs - nothing uploaded and nothing deleted.")
        return

    payload = {
        "source": scraper_config.get("source") or "anofm",
        "scrapedAt": scraped_at,
        "company": COMPANY_NAME,
        "cif": validated["cif"],
        "jobs": valid_jobs,
    }

    jobs_path = root / "scraper" / "jobs.json"
    jobs_path.parent.mkdir(parents=True, exist_ok=True)
    jobs_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Saved scraper/jobs.json")

    company_data = {
        "id": validated["cif"],
        "company": COMPANY_NAME,
        "brand": company_config.get("brand"),
        "status": "activ",
        "location": DEFAULT_LOCATION,
        "website": company_config.get("website"),
        "career": company_config.get("career"),
        "lastScraped": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d"),
    }
    markdown = generate_jobs_markdown(company_data, valid_jobs)
    (root / "docs").mkdir(exist_ok=True)
    (root / "docs" / "jobs.md").write_text(markdown, encoding="utf-8")
    print("Saved docs/jobs.md")

    src_company = pathlib.Path(__file__).resolve().parent / "config" / "company.json"
    (root / "docs" / "company.json").write_text(src_company.read_text(encoding="utf-8"), encoding="utf-8")
    print("Copied scraper/config/company.json -> docs/company.json")

    print("\n=== Step 4: Upsert jobs to SOLR ===")
    if valid_jobs:
        upsert_jobs(valid_jobs)
    else:
        print("No open jobs - nothing uploaded.")

    scraped_urls = {job["url"] for job in valid_jobs}
    stale_urls = [url for url in existing_urls if url not in scraped_urls]

    if stale_urls:
        print(f"\n=== Step 4.5: Delete {len(stale_urls)} stale job(s) ===")
        deleted_count = 0
        for url in stale_urls:
            try:
                print(f"  Deleting: {url}")
                delete_job_by_url(url)
                deleted_count += 1
            except Exception as del_err:
                print(f"  Failed to delete: {url} - {del_err}")
        print(f"Deleted {deleted_count}/{len(stale_urls)} stale job(s)")
    else:
        print("\nNo stale jobs to delete")

    print("\n=== Step 5: Summary ===")
    time.sleep(2)
    final_result = query_solr(COMPANY_CIF)
    print("\n=== SUMMARY ===")
    print(f"Jobs existing in SOLR before scrape: {existing_count}")
    print(f"Jobs scraped from ANOFM: {scraped_count}")
    print(f"Stale jobs attempted: {len(stale_urls)}")
    print(f"Jobs in SOLR after scrape: {final_result['numFound']}")
    print("====================")

    print("\n=== DONE ===")
    print("Scraper completed successfully!")


if __name__ == "__main__":
    try:
        main()
    except Exception as err:
        print("Scraper failed:", err)
        sys.exit(1)
