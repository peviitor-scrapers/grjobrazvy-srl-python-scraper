"""Consistency tests: repo identity, root files, workflow naming, version.

These run everywhere and assert the repo matches the Python template
conventions (equivalent of the template consistency job in the Node.js
workflows).
"""

import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]

EXPECTED_ROOT_FILES = [
    ".gitignore",
    "CHANGELOG.md",
    "CODE_OF_CONDUCT.md",
    "CONTRIBUTING.md",
    "LICENSE",
    "README.md",
    "SECURITY.md",
    "pytest.ini",
    "requirements.txt",
]

REQUIRED_AI_DOCS = [
    "AGENTS.md",
    "BRANCH.md",
    "COMPANY_MODEL.md",
    "files.md",
    "INSTRUCTIONS.md",
    "ISSUES.md",
    "JOB_MODEL.md",
    "MAINTENANCE.md",
    "PUBLIC.md",
    "ROBOTS.md",
    "TOPICS.md",
    "UPDATE-REPO-ABOUT.md",
    "VERIFY.md",
]

REQUIRED_WORKFLOWS = [
    "job-seeker-ro-spider.yml",
    "automation-testing.yml",
    "automation-template-sync-check.yml",
    "job-deep-validate.yml",
    "job-recovery-from-disaster.yml",
]

CURRENT_VERSION = "2.0.2"


def test_required_root_files_exist():
    missing = [f for f in EXPECTED_ROOT_FILES if not (ROOT / f).exists()]
    assert not missing, f"Missing root files: {missing}"


def test_ai_docs_exist():
    ai_dir = ROOT / "ai"
    missing = [f for f in REQUIRED_AI_DOCS if not (ai_dir / f).exists()]
    assert not missing, f"Missing ai docs: {missing}"


def test_workflow_files_exist():
    wf = ROOT / ".github" / "workflows"
    if not wf.exists():
        pytest.skip("no workflows yet")
    missing = [f for f in REQUIRED_WORKFLOWS if not (wf / f).exists()]
    assert not missing, f"Missing workflows: {missing}"


def test_repo_identity_in_readme():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "grjobrazvy" in readme.lower()
    assert "peviitor" in readme.lower()


def test_repo_identity_in_config(company_config):
    assert company_config["company"] == "GRJOBRAZVY S.R.L."
    assert company_config["id"] == "43269194"


def test_changelog_has_current_version():
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert f"## [{CURRENT_VERSION}]" in changelog


def test_readme_badge_matches_changelog():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert re.search(rf"badge/version-{re.escape(CURRENT_VERSION)}-", readme)


def test_gitignore_excludes_python_artifacts():
    gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    for pattern in ("__pycache__", ".pytest_cache", "*.py[cod]"):
        assert pattern in gitignore, f".gitignore missing pattern: {pattern}"
