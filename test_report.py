"""Tests that a report reads correctly in every language. No AI and no database needed."""
import re
from datetime import datetime, timezone

import pytest

import job
import pages
import report

GOOD = {"R1": ("met", "duration_met", {"days": 91, "minimum": 42}, "L01"),
        "R2": ("missing", "duration_short", {"days": 28, "minimum": 42}, "L04"),
        "R3": ("met", "citation_confirmed", {}, "L02"), "R4": ("unclear", "citation_off_topic", {}, "L03"),
        "R5": ("missing", "no_citation", {}, "")}


def row(findings=None, **more):
    texts = {note["id"]: note["text"] for note in job.read_record(job.EXAMPLE)}
    findings = findings or [{"rule": rule, "status": s, "reason": r, "numbers": n, "line_id": line,
                             "quote": texts.get(line, "")} for rule, (s, r, n, line) in GOOD.items()]
    return {"id": 7, "status": "done", "before": 0, "error": None, "result": {"findings": findings},
            "created": datetime(2026, 12, 26, tzinfo=timezone.utc),
            "inputs": {"date": "2026-12-01", "record": job.EXAMPLE}, **more}


def show(code, saved):
    words = pages.tools(code)
    ready = report.prepare(saved, words["t"], words["day"])
    return ready, pages.draw("report", code, user={"email": "a@example.com", "is_demo": False}, report=ready,
                             place=lambda c: f"/{c}/app/runs/7")


@pytest.mark.parametrize("code", pages.LANGUAGES)
def test_one_report_in_every_language(code):
    ready, html = show(code, row())
    t = pages.tools(code)["t"]
    assert ready["state"] == "review" and ready["met"] == 2
    for key in ("report.reason.citation_confirmed", "report.reason.citation_off_topic", "report.no_citation"):
        assert t(key) in html.replace("&#39;", "'")
    assert t("report.reason.duration_short", days=28, minimum=42) in html
    assert "{" not in html.split("</style>")[1].split("<script>")[0]
    assert not re.search("[\U0001F000-\U0001FAFF\u2600-\u27BF]", html)      # no emojis


@pytest.mark.parametrize("code", pages.LANGUAGES)
def test_letter_only_when_everything_is_met(code):
    assert not show(code, row())[0]["letter"]
    all_met = [{**f, "status": "met", "reason": "citation_confirmed", "numbers": {}, "line_id": "L01"}
               for f in row()["result"]["findings"]]
    ready, html = show(code, row(all_met))
    assert ready["state"] == "ready" and ready["letter"].count("\n- ") == 5 and 'id="letter"' in html


@pytest.mark.parametrize("status,state", [("waiting", "queued"), ("working", "running")])
def test_waiting_page(status, state):
    assert f'data-state="{state}"' in show("fr", row(status=status, result=None))[1]


@pytest.mark.parametrize("error,words", [
    ('{"code": "line", "numbers": {"number": 3}}', "Line 3 has no readable date"),
    ('{"code": "date", "numbers": {}}', "Enter a valid request date"),
    ('{"code": "broken", "numbers": {}}', "did not finish"), ("Sorry, this did not work.", "did not finish")])
def test_failed_page_explains(error, words):
    assert words in show("en", row(status="failed", result=None, error=error))[1]


def test_text_from_a_record_never_becomes_code():
    evil = {"date": "2026-12-01", "record": "2026-09-10 | <script>alert(1)</script>"}
    html = show("en", row(inputs=evil))[1]
    assert "<script>alert" not in html and "&lt;script&gt;alert" in html


def test_old_reports_still_open():
    names = [rule["rule"] for rule in job.RULES]
    quote = "Low back pain since 2026-09-01, going down the left leg."
    old = {"blocks": [{"type": "table", "head": ["Rule", "Result", "Why", "Proof"], "rows": [
        [names[0], "\u2705 met", "91 days. The rule needs 42.", quote],
        [names[1], "\u274c missing", "Only 28 days. The rule needs 42.", ""],
        [names[2], "\u2705 met", "Proof found and the quote is real.", "Exam: reduced left ankle reflex."],
        [names[3], "\u26a0\ufe0f human must look", "The quote is not really in that line. A human must look.", "x"],
        [names[4], "\u274c missing", "No proof found in the record.", ""]]}]}
    ready, html = show("en", row(result=old))
    assert [rule["status"] for rule in ready["rules"]] == ["met", "missing", "met", "unclear", "missing"]
    assert ready["rules"][0]["reason"] == "91 days documented. The minimum is 42."
    assert ready["rules"][0]["source"].startswith("Note 1,") and quote in html


@pytest.mark.parametrize("record,code", [("hello", "line"), ("2026-13-45 | text", "line"), ("", "limit")])
def test_bad_records_are_refused(record, code):
    with pytest.raises(job.UserMistake) as mistake:
        job.read_record(record)
    assert mistake.value.code == code


def test_new_cases_show_their_reference_and_notes():
    inputs = {"reference": "CASE-014", "date": "2026-12-01", "notes": [
        {"date": n["date"], "text": n["text"]} for n in job.read_record(job.EXAMPLE)]}
    ready, html = show("fr", row(inputs=inputs))
    assert "CASE-014" in html and len(ready["notes"]) == 5 and ready["rules"][0]["source"]
