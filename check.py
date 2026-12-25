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


def judge(rule, finding, patient):
    """Plain Python decides. The AI is not allowed to have the last word."""
    lines = {x["id"]: x["text"] for x in patient["record"]}
    if not finding.proof_found:
        return "missing", "No proof found in the record."
    quote = finding.quote.strip().lower()
    if len(quote) < 8 or quote not in lines.get(finding.line_id, "").lower():
        return "unclear", "The quote is not really in that line. A human must look."
    if rule["min_days"]:
        try:
            days = days_between(finding.first_date, finding.last_date)
        except ValueError:
            return "unclear", "The dates could not be read. A human must look."
        if days < rule["min_days"]:
            return "missing", f"Only {days} days. The rule needs {rule['min_days']}."
        return "met", f"{days} days. The rule needs {rule['min_days']}."
    return "met", "Proof found and the quote is real."


def check_patient(patient, model=None):
    answers = {}
    for rule in CHECKLIST:
        finding = ask_form(make_question(rule, patient), Finding, model)
        status, why = judge(rule, finding, patient)
        answers[rule["id"]] = {"status": status, "why": why,
                               "line_id": finding.line_id, "quote": finding.quote}
    return answers


if __name__ == "__main__":
    patient = json.load(open("patients.json"))[0]
    for rule_id, answer in check_patient(patient).items():
        print(rule_id, answer["status"].upper(), "|", answer["why"], "|", answer["quote"])