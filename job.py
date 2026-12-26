"""job.py - what THIS app does. The front desk and the kitchen both read this file."""
import json
import re
from datetime import date

import settings

NAME, COLOR = "AuthHound", "#14507a"
TAGLINE = "Finds the proof an insurer asks for, and shows what is missing."
WARNING = "DEMO. Pretend patients only. Never write about a real person."
PRICE = settings.price_text("professional")

with open("checklist.json") as file:
    RULES = json.load(file)
EXAMPLE = """2026-09-10 | Low back pain since 2026-09-01, going down the left leg.
2026-11-20 | Exam: reduced left ankle reflex.
2026-11-06 | X-ray lumbar spine done. No fracture seen.
2026-11-29 | Physiotherapy report: sessions from 2026-10-10 to 2026-11-28.
2026-11-27 | MRI safety questionnaire given to patient to take home."""

ACTIONS = {
    "check": {"title": "Check a pretend record", "button": "Check the rules", "fields": [
        {"name": "date", "label": "Request date", "type": "date", "start": "2026-12-01",
         "must": True},
        {"name": "record", "label": "The record: one line per note, like  2026-09-10 | text",
         "type": "long", "start": EXAMPLE, "must": True, "max": 20000}]},
}
MOST_NOTES = settings.PRODUCT["limits"]["notes_per_case"]


class UserMistake(Exception):
    """Something the member can fix. It has a code, like "line", and numbers for the message."""
    def __init__(self, code, **numbers):
        super().__init__(code)
        self.code, self.numbers = code, numbers


def read_record(text):
    """Turn the pasted lines into numbered notes."""
    record = []
    for number, row in enumerate(text.splitlines(), 1):
        if row.strip():
            found = re.fullmatch(r"\s*(\d{4}-\d\d-\d\d)\s*\|\s*(.+?)\s*", row)
            if not found or not real_date(found[1]):
                raise UserMistake("line", number=number)
            record.append({"id": f"L{len(record) + 1:02d}", "date": found[1], "text": found[2]})
    if not record or len(record) > MOST_NOTES:
        raise UserMistake("limit", count=MOST_NOTES)
    return record


def real_date(text):
    try:
        return bool(date.fromisoformat(text))
    except ValueError:
        return False


def run(action, inputs, files, user_id):
    """Check one case. The answer holds codes and numbers only: the pages add the words."""
    from check import check_patient
    if not real_date(inputs["date"]):
        raise UserMistake("date")
    record = read_record(inputs["record"])
    answers = check_patient({"record": record, "request_date": inputs["date"]})
    return {"findings": [{"rule": rule, **answer} for rule, answer in answers.items()]}
