"""Unit tests for config loading and structure."""

import json
import pathlib
import subprocess

import pytest


def _remote_owner():
    try:
        out = subprocess.check_output(["git", "remote", "get-url", "origin"], text=True)
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("git remote not available")
    owner = out.strip().split("/")[-2]
    assert owner
    return owner


def test_company_config_shape(company_config):
    assert company_config["id"].isdigit()
    assert company_config["company"]
    assert isinstance(company_config["brand"], str)
    assert company_config["status"] == "activ"
    assert isinstance(company_config["location"], list)
    assert company_config["location"]
    assert isinstance(company_config["website"], list)
    assert isinstance(company_config["career"], list)
    owner = _remote_owner()
    assert owner in company_config["scraperFile"]
    assert "job-seeker-ro-spider.yml" in company_config["scraperFile"]


def test_company_config_id_is_numeric(company_config):
    assert company_config["id"].isdigit()


def test_scraper_config_shape(scraper_config):
    assert scraper_config["source"] == "anofm"
    assert scraper_config["apiBase"] == "https://api.peviitor.ro/v1"
    assert scraper_config["jobDetailsPrefix"].startswith("https://mediere.anofm.ro/")
    assert int(scraper_config["maxAgeDays"]) > 0
    assert scraper_config["userAgent"] == "job_seeker_ro_spider"


def test_configs_are_json_files():
    root = pathlib.Path(__file__).resolve().parents[2]
    for name in ("company.json", "scraper.json"):
        p = root / "scraper" / "config" / name
        assert p.exists()
        json.loads(p.read_text(encoding="utf-8"))
