"""Tests for the history page. No AI and no database needed."""
import re
from datetime import datetime, timezone

import pytest

import history
import pages

NOW = datetime(2026, 12, 26, 9, 30, tzinfo=timezone.utc)
USER = {"email": "a@example.com", "is_demo": False}


def row(number, state, reference="", findings=None):
    return {"id": number, "reference": reference, "state": state, "created": NOW,
            "finished": NOW if findings else None, "result": findings and {"findings": findings}}


ROWS = [row(3, "queued"), row(2, "incomplete", "<b>CASE-2", [{"status": "met"}, {"status": "missing"}]), row(1, "failed")]


def show(code, rows, last=1, **wish):
    return pages.draw("runs", code, user=USER, rows=history.prepare(rows, pages.tools(code)["day"]), last=last,
                      wish={"q": "", "status": "", "page": 1, **wish}, states=history.STATES,
                      turn=lambda number: f"?page={number}", place=lambda c: f"/{c}/app/runs")


@pytest.mark.parametrize("query,wish", [
    ({}, ("", "", 1)), ({"q": "  case   14 ", "status": "ready", "page": "3"}, ("case 14", "ready", 3)),
    ({"q": "a\0b" + "x" * 99, "status": "'; DROP TABLE jobs", "page": "-1"}, ("ab" + "x" * 38, "", 1)),
    ({"page": "99999999999"}, ("", "", 1)), ({"page": "\u0663"}, ("", "", 1)), ({"page": "0"}, ("", "", 1))])
def test_nonsense_in_the_address_is_ignored(query, wish):
    assert tuple(history.wishes(query).values()) == wish


@pytest.mark.parametrize("total,count", [(0, 1), (20, 1), (21, 2), (41, 3)])
def test_page_count(total, count):
    assert history.page_count(total) == count


@pytest.mark.parametrize("code", pages.LANGUAGES)
def test_history_in_every_language(code):
    html, t = show(code, ROWS, last=3, page=2), pages.tools(code)["t"]
    assert t("status.incomplete") in html and t("report.summary", met=1, total=2) in html and "#3" in html
    assert "&lt;b&gt;CASE-2" in html and "<b>CASE" not in html and html.count("data-busy") >= 1
    assert "?page=1" in html and "?page=3" in html and f'href="/{code}/app/runs/2"' in html
    assert "{" not in html.split("</style>")[1].split("<script>")[0]
    assert not re.search("[\U0001F000-\U0001FAFF\u2600-\u27BF]", html)


@pytest.mark.parametrize("code", pages.LANGUAGES)
def test_empty_history_and_no_match_are_different(code):
    t = pages.tools(code)["t"]
    empty, nothing = show(code, []), show(code, [], q="zzz")
    assert t("runs.empty.title") in empty and 'role="search"' not in empty
    assert t("runs.no_match") in nothing and 'value="zzz"' in nothing and t("runs.empty.body") not in nothing
