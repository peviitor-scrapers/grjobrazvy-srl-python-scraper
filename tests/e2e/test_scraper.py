"""End-to-end test: read the real ANOFM source for this company.

ANOFM may legitimately have zero open postings for the company at a given
moment, so the test asserts the response is a well-formed job list rather
than a minimum count. Skips (rather than fails) when the source is
unreachable, so that CI does not break on transient network issues.
"""

import socket

import pytest

from scraper import index


def _source_reachable():
    try:
        with socket.create_connection(("mediere.anofm.ro", 443), timeout=5):
            return True
    except OSError:
        return False


def test_read_real_source():
    if not _source_reachable():
        pytest.skip("mediere.anofm.ro not reachable")
    try:
        jobs = index.find_jobs(first_page_only=True)
    except RuntimeError as exc:
        pytest.skip(str(exc))

    assert isinstance(jobs, list)
    urls = {job["url"] for job in jobs}
    assert len(urls) == len(jobs), "duplicate job URLs found"
    for job in jobs:
        assert job["url"].startswith(index.JOB_DETAILS_PREFIX)
        assert job["title"]
        assert not job["title"][:6].isdigit(), f"COR code left in title: {job['title']!r}"
        assert job["location"] == list(index.DEFAULT_LOCATION)


def test_source_prefix_matches_scraper_config():
    assert index.JOB_DETAILS_PREFIX.startswith("https://mediere.anofm.ro/app/module/mediere/job/")
    assert index.MAX_AGE_DAYS == 180
