# Changelog

Toate modificările notabile ale proiectului sunt documentate aici.
Formatul urmează [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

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
