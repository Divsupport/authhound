"""The real brain. The AI FINDS the proof. Normal code CHECKS the proof."""
import json
from datetime import date

from pydantic import BaseModel

from ai import ask_form

CHECKLIST = json.load(open("checklist.json"))


class Finding(BaseModel):       # the form the AI must fill in
    proof_found: bool           # is there proof, yes or no?
    line_id: str                # which line? like "L04"
    quote: str                  # the exact words, copied
    first_date: str             # YYYY-MM-DD, or "" if not needed
    last_date: str


def make_question(rule, patient):
    record = "\n".join(f'{x["id"]} | {x["date"]} | {x["text"]}' for x in patient["record"])
    return f"""You check paperwork. Look for proof of ONE rule in a patient record.
Rule: {rule["rule"]}
Dates: {rule["dates"] or 'leave both dates empty'}
Request date: {patient["request_date"]}

Important:
- "ordered", "referred" or "given to take home" is NOT the same as done.
- Copy the quote exactly from one line. Do not change any word.
- Do not count days yourself. Only copy the dates.
- No proof? Then proof_found is false and the other boxes are empty.

Record:
{record}"""


def days_between(first, last):
    return (date.fromisoformat(last) - date.fromisoformat(first)).days


def on_subject(rule, text):
    """Is this line about the rule at all? It needs one word from every group in "about"."""
    text = text.lower()
    return all(any(word in text for word in group) for group in rule["about"])


def judge(rule, finding, patient):
    """Plain Python decides. The AI is not allowed to have the last word.
    Gives back: status, reason code, numbers for the reason. The pages turn codes into words."""
    lines = {x["id"]: x["text"] for x in patient["record"]}
    if not finding.proof_found:
        return "missing", "no_citation", {}
    quote, line = finding.quote.strip().lower(), lines.get(finding.line_id, "")
    if len(quote) < 8 or quote not in line.lower():
        return "unclear", "citation_unconfirmed", {}
    if not on_subject(rule, line):                 # a real quote, but about something else
        return "unclear", "citation_off_topic", {}
    if rule["min_days"]:
        try:
            days = days_between(finding.first_date, finding.last_date)
        except ValueError:
            return "unclear", "dates_unreadable", {}
        numbers = {"days": days, "minimum": rule["min_days"]}
        if days < rule["min_days"]:
            return "missing", "duration_short", numbers
        return "met", "duration_met", numbers
    return "met", "citation_confirmed", {}


def check_patient(patient, model=None):
    answers = {}
    for rule in CHECKLIST:
        finding = ask_form(make_question(rule, patient), Finding, model)
        status, reason, numbers = judge(rule, finding, patient)
        shown = reason not in ("no_citation", "citation_unconfirmed")      # never show a made-up quote
        answers[rule["id"]] = {"status": status, "reason": reason, "numbers": numbers,
                               "line_id": finding.line_id if shown else "",
                               "quote": finding.quote.strip() if shown else ""}
    return answers


if __name__ == "__main__":
    patient = json.load(open("patients.json"))[0]
    for rule_id, answer in check_patient(patient).items():
        print(rule_id, answer["status"].upper(), "|", answer["reason"], "|", answer["quote"])
