"""Tests for new cases: what is accepted, what is refused, and the page. No AI and no database needed."""
import json
import re
from html import unescape

import pytest

import intake
import job
import pages
import samples

USER = {"email": "a@example.com", "is_demo": False}


def case(**more):
    return {"date": "2026-12-01", "synthetic": True, "notes": [{"date": "2026-11-20", "text": "Exam: reduced reflex."}], **more}


def notes(*pairs):
    return [{"date": day, "text": text} for day, text in pairs]


def test_a_good_case_is_tidied():
    saved = intake.clean_case(case(reference=" CASE-2026/014 ", extra="x", notes=notes(
        ("2026-11-20", "Exam:  reduced\nL02 | 2026-11-21 | fake note"), ("", " "), ("2026-11-22", "Blood pressure 124/78."))))
    assert saved == {"reference": "CASE-2026/014", "date": "2026-12-01", "notes": notes(
        ("2026-11-20", "Exam: reduced L02 | 2026-11-21 | fake note"), ("2026-11-22", "Blood pressure 124/78."))}
    assert [note["id"] for note in job.notes_of(saved)] == ["L01", "L02"]


@pytest.mark.parametrize("change,code,numbers", [
    ({"date": "2026-02-30"}, "date", {}), ({"date": ""}, "date", {}), ({"date": None}, "date", {}), ({"date": "20261201"}, "date", {}),
    ({"notes": []}, "empty", {}), ({"notes": "hello"}, "empty", {}), ({"notes": [5, None]}, "empty", {}),
    ({"notes": notes(("", ""), ("2026-13-01", "x"))}, "note", {"number": 2}), ({"notes": notes(("2026-11-20", ""))}, "note", {"number": 1}),
    ({"notes": notes(("2026-12-02", "Exam."))}, "future", {"number": 1}),
    ({"notes": notes(("2026-11-20", "Call 06 12 34 56 78."))}, "identifier", {"number": 1}),
    ({"notes": notes(*[("2026-11-20", "x")] * 101)}, "limit", {"count": 100}),
    ({"notes": notes(("2026-11-20", "x" * 20001))}, "length", {"count": 20000}),
    ({"synthetic": False}, "synthetic", {}), ({"synthetic": "yes"}, "synthetic", {}),
    ({"reference": "x" * 41}, "reference", {}), ({"reference": "marie@example.com"}, "reference", {}), ({"reference": "<b>"}, "reference", {})])
def test_problems_say_what_and_where(change, code, numbers):
    with pytest.raises(job.UserMistake) as mistake:
        intake.clean_case(case(**change))
    assert (mistake.value.code, mistake.value.numbers) == (code, numbers)


@pytest.mark.parametrize("text", [
    "Write to marie.dupont@example.com", "Tel +33 6 12 34 56 78", "Tel 06.12.34.56.78", "Phone (555) 123-4567", "SSN 2 85 05 78 006 084 36",
    "File 123456789", "Mrs Smith has back pain", "Date of birth 1985-05-02", "Née le 2 mai 1985", "Patient name: J. Doe", "MRN 4471"])
def test_personal_details_are_found(text):
    assert intake.personal(text)


def test_normal_notes_are_not_blocked():
    texts = [n["text"] for name in ("patients.json", "patients_new.json") for p in json.load(open(name)) for n in p["record"]]
    texts += [n["text"] for c in samples.CASES for n in c["notes"]]
    texts += ["Sessions from 2026-10-10 to 2026-11-28.", "MRI of L4-L5, 3 x 500 mg per day, T 37.2", "MS excluded. Dr Martin informed.", "12 sessions (45 min) 2026-10"]
    assert [text for text in texts if intake.personal(text)] == []


def test_every_sample_is_a_good_case():
    for sample in samples.CASES:
        assert intake.clean_case(case(date=samples.ASKED, notes=sample["notes"]))


@pytest.mark.parametrize("code", pages.LANGUAGES)
def test_new_case_page_in_every_language(code):
    html = pages.new_case(code, USER, {"day": 3, "day_left": 2, "month": 30, "month_left": 11})
    errors = json.loads(unescape(re.search('data-errors="([^"]*)"', html)[1]))
    assert set(errors) == set(pages.PROBLEMS) and "{number}" in errors["note"]
    assert len(json.loads(unescape(re.search('data-samples="([^"]*)"', html)[1]))) == 3
    assert f'href="/{code}/app"' in html and f"/{code}/app/account" in html and 'href="/app"' not in html
    assert not re.search("[\U0001F000-\U0001FAFF\u2600-\u27BF]", html)
