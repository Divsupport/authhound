"""Tests that every page and helper uses the same numbers. No AI needed."""
from pathlib import Path

import job
import settings

HERE = Path(__file__).parent


def test_price_comes_from_the_shared_file():
    shown = float(job.PRICE.split(" ")[0])
    assert round(shown * 100) == settings.PLANS["professional"]["price_cents"]


def test_legal_page_has_no_empty_places():
    page = settings.fill((HERE / "legal.html").read_text())
    assert "{{" not in page and "<mark" not in page
    assert settings.days(settings.KEEP["case_days"]) in page


def test_backups_are_kept_as_long_as_we_say():
    assert f'-mtime +{settings.KEEP["backup_days"]} ' in (HERE / "backup.sh").read_text()


def test_old_limits_are_gone():
    assert "FREE_PER_DAY" not in (HERE / ".env.example").read_text()


def test_extra_checks_work_only_at_home(monkeypatch):
    monkeypatch.setenv("EXTRA_CHECKS", "50")
    monkeypatch.setenv("SITE_URL", "http://localhost:8002")
    assert settings.extra_checks() == 50
    monkeypatch.setenv("SITE_URL", "https://example.com")
    assert settings.extra_checks() == 0
