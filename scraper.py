#!/usr/bin/env python3
"""Scraper pentru GRJOBRAZVY S.R.L. (CIF 43269194) - peviitor.ro.

Sursa: API-ul public al portalului ANOFM (mediere.anofm.ro), filtrat după
employer_tax_code = CIF. Sunt excluse anunțurile mai vechi de 180 de zile.
Repo dedicat deoarece runnerul central ANOFM nu livrează joburile acestei firme
(GET /v1/scraper/jobs/?cif=43269194 -> 404 la data verificării).
"""

import argparse
import html as H
import json
import urllib.request
from datetime import date, datetime, timezone

CIF = "43269194"
COMPANY = 'GRJOBRAZVY S.R.L.'
LOCATION = 'Șelimbăr'
SOURCE = "https://mediere.anofm.ro/api/entity/vw_public_job_posting"
API = SOURCE
LINK = "https://mediere.anofm.ro/app/module/mediere/job/{}"
UPLOAD_URL = "https://api.peviitor.ro/v1/scraper/jobs/upload/"
USER_AGENT = 'grjobrazvy-srl-python-scraper'
MAX_AGE = 180


def clean(text):
    return H.unescape(" ".join(str(text or "").split())).strip()


def find_jobs():
    jobs, page = [], 1
    seen = set()
    while True:
        body = json.dumps({
            "current": page, "rowCount": 100,
            "sort": {"created_at": "desc"},
            "employer_tax_code": CIF,
        }).encode("utf-8")
        req = urllib.request.Request(
            API, data=body, method="POST",
            headers={ "Content-Type": "application/json", "User-Agent": USER_AGENT },
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            payload = json.loads(resp.read().decode("utf-8", "replace"))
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
            job_id = str(row.get("id") or "")
            title = clean(row.get("cor_name") or row.get("occupation"))
            if not job_id or not title or job_id in seen:
                continue
            seen.add(job_id)
            jobs.append({
                "title": title,
                "url": LINK.format(job_id),
                "date": published,
                "location": clean((row.get("address_locality_name") or "").split(" > ")[0]),
            })
        if not rows or len(seen) >= int(payload.get("total") or 0):
            break
        page += 1
    return jobs


def build_job(job, scraped_at):
    return {
        "url": job["url"],
        "title": job["title"],
        "company": COMPANY,
        "cif": CIF,
        "location": [LOCATION],
        "workmode": "on-site",
        "date": scraped_at,
        "status": "scraped",
    }

def upload(jobs):
    body = json.dumps(jobs, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        UPLOAD_URL, data=body, method="POST",
        headers={"Content-Type": "application/json", "User-Agent": USER_AGENT},
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read().decode("utf-8", "replace")


def emit(jobs):
    print(json.dumps(jobs, indent=2, ensure_ascii=False))
    if args_upload:
        if jobs:
            print("Uploading...")
            print(upload(jobs))
        else:
            print("No jobs found - nothing to upload.")
    else:
        print("DRY RUN - nothing was sent. Run with --upload to send the jobs.")
def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--upload", action="store_true")
    global args_upload
    args_upload = parser.parse_args().upload
    scraped_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    print(f"Sursa: {SOURCE}")
    jobs = find_jobs()
    print(f"Joburi gasite: {len(jobs)}")
    for job in jobs:
        print(f"  - {job['title']} | {job.get('date', '')} | {job['url']}")
    emit([build_job(j, scraped_at) for j in jobs])


if __name__ == "__main__":
    main()
