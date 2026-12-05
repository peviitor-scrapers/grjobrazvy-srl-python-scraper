"""Unit tests for the ANOFM job source (title cleaning, filtering, mapping)."""

import datetime
import json
from datetime import date, timedelta

import pytest

from scraper import index
from scraper.config import company_config, scraper_config

CIF = company_config["id"]
PREFIX = scraper_config["jobDetailsPrefix"]


def _row(job_id, title, published, expiry=None):
    return {
        "id": job_id,
        "cor_name": title,
        "occupation": title,
        "created_at": published,
        "job_expiry_date": expiry or "",
        "address_locality_name": "SIBIU > Selimbar",
    }


class TestCleanTitle:
    def test_strips_cor_code_prefix(self):
        assert index.clean_title("962101 - CURIER") == "CURIER"
        assert index.clean_title("962101-CURIER") == "CURIER"
        assert index.clean_title("962101 CURIER") == "CURIER"
        assert index.clean_title("962101. CURIER") == "CURIER"

    def test_strips_repeated_cor_code_prefix(self):
        assert index.clean_title("962101 - 962101 - CURIER") == "CURIER"

    def test_keeps_plain_title(self):
        assert index.clean_title("CURIER") == "CURIER"

    def test_keeps_original_when_only_code(self):
        assert index.clean_title("962101 - ") == "962101 -"


class TestFindJobs:
    def test_cleans_titles_and_keeps_fresh_jobs(self):
        today = date.today()
        rows = [
            _row("1", "962101 - CURIER", today.isoformat()),
            _row("2", "INGINER", (today - timedelta(days=10)).isoformat()),
        ]
        index.fetch_page = lambda page: {"rows": rows, "total": len(rows)}
        jobs = index.find_jobs()
        assert [j["title"] for j in jobs] == ["CURIER", "INGINER"]
        assert all(j["url"].startswith(PREFIX) for j in jobs)
        assert all(j["location"] == ["Șelimbăr"] for j in jobs)

    def test_drops_old_and_expired_jobs(self):
        today = date.today()
        rows = [
            _row("old", "VECHI", (today - timedelta(days=181)).isoformat()),
            _row("expired", "EXPIRAT", today.isoformat(),
                 (today - timedelta(days=1)).isoformat()),
            _row("fresh", "NOU", today.isoformat(),
                 (today + timedelta(days=30)).isoformat()),
        ]
        index.fetch_page = lambda page: {"rows": rows, "total": len(rows)}
        jobs = index.find_jobs()
        assert [j["url"] for j in jobs] == [PREFIX + "fresh"]

    def test_deduplicates_by_id(self):
        today = date.today().isoformat()
        rows = [_row("1", "A", today), _row("1", "A", today)]
        index.fetch_page = lambda page: {"rows": rows, "total": len(rows)}
        assert len(index.find_jobs()) == 1

    def test_paginates_until_total(self, monkeypatch):
        monkeypatch.setattr(index, "ROW_COUNT", 2)
        today = date.today().isoformat()

        def fake_page(page):
            if page == 1:
                return {"rows": [_row("1", "A", today), _row("2", "B", today)], "total": 3}
            return {"rows": [_row("3", "C", today)], "total": 3}

        index.fetch_page = fake_page
        jobs = index.find_jobs()
        assert [j["url"] for j in jobs] == [PREFIX + str(i) for i in (1, 2, 3)]

    def test_first_page_only(self):
        today = date.today().isoformat()
        calls = []

        def fake_page(page):
            calls.append(page)
            return {"rows": [_row("1", "A", today)], "total": 500}

        index.fetch_page = fake_page
        jobs = index.find_jobs(first_page_only=True)
        assert len(jobs) == 1
        assert calls == [1]

    def test_raises_when_api_unreachable(self):
        import requests

        def boom(page):
            raise requests.ConnectionError("down")

        index.fetch_page = boom
        with pytest.raises(RuntimeError, match="ANOFM indisponibil"):
            index.find_jobs()


class TestMapping:
    def test_map_to_job_model(self):
        index.COMPANY_NAME = "GRJOBRAZVY S.R.L."
        job = index.map_to_job_model(
            {"url": PREFIX + "1", "title": "CURIER", "location": ["Șelimbăr"]},
            CIF,
            scraped_at="2026-12-05T12:00:00Z",
        )
        assert job["company"] == "GRJOBRAZVY S.R.L."
        assert job["cif"] == CIF
        assert job["date"] == "2026-12-05T12:00:00Z"
        assert job["status"] == "scraped"
        assert job["workmode"] == "on-site"
        assert job["location"] == ["Șelimbăr"]

    def test_map_to_job_model_strips_cor_code(self):
        job = index.map_to_job_model(
            {"url": PREFIX + "1", "title": index.clean_title("962101 - CURIER")},
            CIF,
            scraped_at="2026-12-05T12:00:00Z",
        )
        assert job["title"] == "CURIER"

    def test_is_valid_job_rejects_foreign_url(self):
        job = {"url": "https://www.ejobs.ro/job/x", "title": "X",
               "date": index._utcnow()}
        assert index.is_valid_job(job) is False

    def test_is_valid_job_rejects_empty_title(self):
        job = {"url": PREFIX + "1", "title": "  ", "date": index._utcnow()}
        assert index.is_valid_job(job) is False

    def test_is_valid_job_rejects_bad_date(self):
        job = {"url": PREFIX + "1", "title": "CURIER", "date": "2026-12-05"}
        assert index.is_valid_job(job) is False


def test_main_dry_run_writes_payload(tmp_path, monkeypatch):
    fake_jobs = [
        {"url": PREFIX + str(i), "title": f"Job {i}", "location": ["Șelimbăr"],
         "date": date.today().isoformat()}
        for i in range(2)
    ]
    monkeypatch.setattr(index, "query_solr", lambda cif: {"numFound": 1, "docs": []})
    monkeypatch.setattr(index, "upsert_jobs", lambda jobs: None)
    monkeypatch.setattr(index, "delete_job_by_url", lambda url: None)
    monkeypatch.setattr(index, "upsert_company", lambda cfg: None)
    monkeypatch.setattr(index, "find_jobs", lambda first_page_only=False: fake_jobs)
    monkeypatch.setattr(index, "validate_and_get_company", lambda: {
        "company": "GRJOBRAZVY S.R.L.", "cif": CIF, "status": "active",
        "address": "Șelimbăr"})

    index.main(root=tmp_path)
    out = tmp_path / "scraper" / "jobs.json"
    assert out.exists()
    data = json.loads(out.read_text(encoding="utf-8"))
    assert len(data["jobs"]) == 2
    assert (tmp_path / "docs" / "jobs.md").exists()
    assert (tmp_path / "docs" / "company.json").exists()


def test_main_aborts_before_writing_when_all_jobs_invalid(tmp_path, monkeypatch):
    monkeypatch.setattr(index, "query_solr", lambda cif: {"numFound": 0, "docs": []})
    monkeypatch.setattr(index, "validate_and_get_company", lambda: {
        "company": "GRJOBRAZVY S.R.L.", "cif": CIF, "status": "active",
        "address": "Șelimbăr"})
    monkeypatch.setattr(index, "upsert_company", lambda cfg: None)
    monkeypatch.setattr(index, "find_jobs", lambda first_page_only=False: [
        {"url": "https://evil.example/job", "title": "X", "date": date.today().isoformat()}
    ])
    uploads = []
    deletes = []
    monkeypatch.setattr(index, "upsert_jobs", lambda jobs: uploads.append(jobs))
    monkeypatch.setattr(index, "delete_job_by_url", lambda url: deletes.append(url))

    index.main(root=tmp_path)
    assert uploads == []
    assert deletes == []
    assert not (tmp_path / "scraper" / "jobs.json").exists()
