import unittest
from unittest import mock

from scraper import anaf, api, index
from scraper.config import company_config, scraper_config


class TestConfig(unittest.TestCase):
    def test_company_identity(self):
        self.assertEqual(company_config["id"], '43269194')
        self.assertEqual(company_config["company"], 'GRJOBRAZVY S.R.L.')
        self.assertEqual(scraper_config["source"], "anofm")

    def test_prefix_is_anofm_job_url(self):
        self.assertTrue(scraper_config["jobDetailsPrefix"].startswith("https://mediere.anofm.ro/"))


class TestMapping(unittest.TestCase):
    def test_map_to_job(self):
        job = index.map_to_job(
            {"title": "Test Job", "url": "https://example.com/job", "date": "2026-11-30"},
            "2026-11-30T12:00:00Z",
        )
        self.assertEqual(job["cif"], '43269194')
        self.assertEqual(job["company"], 'GRJOBRAZVY S.R.L.')
        self.assertEqual(job["location"], ['Șelimbăr'])
        self.assertEqual(job["status"], "scraped")


class TestCleanTitle(unittest.TestCase):
    def test_strips_cor_code_prefix(self):
        self.assertEqual(anaf.clean_title("962101 - CURIER"), "CURIER")
        self.assertEqual(anaf.clean_title("962101-CURIER"), "CURIER")
        self.assertEqual(anaf.clean_title("962101 CURIER"), "CURIER")
        self.assertEqual(anaf.clean_title("962101. CURIER"), "CURIER")

    def test_strips_repeated_cor_code_prefix(self):
        self.assertEqual(anaf.clean_title("962101 - 962101 - CURIER"), "CURIER")

    def test_keeps_plain_title(self):
        self.assertEqual(anaf.clean_title("CURIER"), "CURIER")

    def test_map_to_job_strips_cor_code(self):
        job = index.map_to_job(
            {"title": "962101 - CURIER", "url": "https://mediere.anofm.ro/app/module/mediere/job/1",
             "date": "2026-12-05"},
            "2026-12-05T12:00:00Z",
        )
        self.assertEqual(job["title"], "CURIER")


class TestCleanup(unittest.TestCase):
    def test_stale_urls_only_for_our_source(self):
        existing = [
            {"url": "https://mediere.anofm.ro/app/module/mediere/job/1"},
            {"url": "https://www.9to5.ro/loc-de-munca/test/"},
        ]
        fresh = {"https://mediere.anofm.ro/app/module/mediere/job/2"}
        stale = api.stale_urls(existing, fresh, scraper_config["jobDetailsPrefix"])
        self.assertEqual(stale, ["https://mediere.anofm.ro/app/module/mediere/job/1"])

    def test_cleanup_deletes_only_stale_jobs_from_our_source(self):
        existing = [
            {"url": "https://mediere.anofm.ro/app/module/mediere/job/1"},
            {"url": "https://mediere.anofm.ro/app/module/mediere/job/2"},
            {"url": "https://www.9to5.ro/loc-de-munca/test/"},
        ]
        fresh = {"https://mediere.anofm.ro/app/module/mediere/job/2"}
        with mock.patch.object(api, "query_jobs", return_value=existing), \
                mock.patch.object(api, "delete_job", return_value=True) as delete:
            deleted, failed = api.cleanup_stale(
                company_config["id"], fresh, scraper_config["jobDetailsPrefix"], verify=False)
        self.assertEqual(deleted, [existing[0]["url"]])
        self.assertEqual(failed, [])
        delete.assert_called_once_with(existing[0]["url"])


if __name__ == "__main__":
    unittest.main()
