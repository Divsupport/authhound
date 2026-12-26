"""Tests that need no AI. Run:  uv run --with pytest pytest"""
from check import CHECKLIST, Finding, judge

PATIENT = {"record": [{"id": "L01", "date": "2026-11-28",
                       "text": "Physiotherapy report: sessions from A to B."}]}


def finding(quote, first, last, found=True):
    return Finding(proof_found=found, line_id="L01", quote=quote,
                   first_date=first, last_date=last)


def test_enough_days():
    f = finding("Physiotherapy report", "2026-10-01", "2026-11-28")
    assert judge(CHECKLIST[1], f, PATIENT)[0] == "met"


def test_not_enough_days():
    f = finding("Physiotherapy report", "2026-11-01", "2026-11-28")
    assert judge(CHECKLIST[1], f, PATIENT)[0] == "missing"


def test_made_up_quote_goes_to_a_human():
    f = finding("The patient is totally fine", "2026-10-01", "2026-11-28")
    assert judge(CHECKLIST[1], f, PATIENT)[0] == "unclear"


def test_no_proof():
    assert judge(CHECKLIST[1], finding("", "", "", False), PATIENT)[0] == "missing"