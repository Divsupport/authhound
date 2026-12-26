"""Tests that need no AI. Run:  uv run --with pytest pytest"""
import json

from check import CHECKLIST, Finding, judge, on_subject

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


def test_real_quote_about_something_else_goes_to_a_human():
    f = finding("Physiotherapy report", "2026-10-01", "2026-11-28")
    assert judge(CHECKLIST[0], f, PATIENT)[:2] == ("unclear", "citation_off_topic")


def test_every_right_answer_is_on_subject():
    for patient in json.load(open("patients.json")):
        for rule in CHECKLIST:
            quote = patient["truth"][rule["id"]]["quote"]
            assert not quote or on_subject(rule, quote), quote


def test_wrist_x_ray_is_not_a_back_x_ray():
    assert not on_subject(CHECKLIST[3], "X-ray of left wrist in childhood, healed.")


def test_no_proof():
    assert judge(CHECKLIST[1], finding("", "", "", False), PATIENT)[0] == "missing"
