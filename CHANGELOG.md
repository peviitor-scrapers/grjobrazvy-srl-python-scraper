# Changelog

Toate modificările notabile ale proiectului sunt documentate aici.
Formatul urmează [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [2.0.2] - 2026-12-05

### Changed

- Aliniere completă la modelul canonic
  [`nova-power-gas-sa-python-scraper`](https://github.com/peviitor-scrapers/nova-power-gas-sa-python-scraper):
  modulele partajate (`api.py`, `anaf.py`, `company.py`, `job_validator.py`,
  `validate_jobs.py`, `markdown_generator.py`, `config/__init__.py`) sunt
  versiunile template, bazate pe `requests`.
- Logica sursei ANOFM (citire, curățare COR, filtru de vechime, expirare) a
  trecut din `scraper/anaf.py` în `scraper/index.py`; `anaf.py` rămâne doar
  validarea companiei și `search_anofm`.
- Testele au fost restructurate în `tests/unit`, `tests/integration`,
  `tests/e2e`, `tests/consistency`, cu `tests/conftest.py` și `pytest.ini`.
- `README.md` rescris în engleză, cu secțiunile template și badge-uri.
- `docs/index.html` este pagină statică (nu mai este generată de scraper).
- Cele 5 workflow-uri au fost sincronizate cu template-ul Nova, cu protecție
  pentru `brand`/`website`/`career` lipsă (nu se mai scrie `"null"`).

### Added

- `scraper/company.py` (validare companie cu fallback pe config).
- 13 documente în `ai/` (`AGENTS`, `BRANCH`, `COMPANY_MODEL`, `files`,
  `INSTRUCTIONS`, `ISSUES`, `JOB_MODEL`, `MAINTENANCE`, `PUBLIC`, `ROBOTS`,
  `TOPICS`, `UPDATE-REPO-ABOUT`, `VERIFY`).
- `docs/test-results/` pentru rapoartele HTML ale testelor.

### Removed

- `scraper/recover.py` - recuperarea companiei se face din workflow-ul
  `job-recovery-from-disaster.yml`.

## [2.0.1] - 2026-12-05

### Fixed

- Titlurile ANOFM nu mai conțin codul COR (`962101 - CURIER` → `CURIER`).
  Regula se aplică la citirea sursei și, ca plasă de siguranță, în maparea
  către payload.

## [2.0.0] - 2026-12-02

### Changed

- Restructurare conform `18-scraper-components.md`: cod în `scraper/`
  (`index.py`, `anaf.py`, `api.py`, `job_validator.py`, `validate_jobs.py`,
  `markdown_generator.py`, `recover.py`, `config/`), teste, `docs/`, `ai/`.
- Workflow-uri separate: `job-seeker-ro-spider.yml`, `automation-testing.yml`,
  `job-deep-validate.yml`, `automation-template-sync-check.yml`,
  `job-recovery-from-disaster.yml`.

### Added

- Ștergerea automată a joburilor expirate sau dispărute din sursă, limitată la
  prefixul ANOFM al acestei firme.
- Validare `head`/`content` prin `python -m scraper.validate_jobs`.
- Pagina de prezentare `docs/index.html`, generată împreună cu `docs/jobs.md`.

## [1.0.0] - 2026-11-30

### Added

- Scraper Python pentru GRJOBRAZVY S.R.L. (CIF `43269194`), sursa ANOFM.
- Publicare în peviitor și workflow zilnic.
