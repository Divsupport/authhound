"""job.py - what THIS app does. The front desk and the kitchen both read this file."""
import json
import re

import settings

NAME, EMOJI, COLOR = "AuthHound", "🐕", "#14507a"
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
ICON = {"met": "✅ met", "missing": "❌ missing", "unclear": "⚠️ human must look"}


class UserMistake(Exception):
    """Something the member can fix, like a wrong file."""


def run(action, inputs, files, user_id):
    from check import check_patient
    record = []
    for row in inputs["record"].splitlines():
        if row.strip():
            found = re.fullmatch(r"\s*(\d{4}-\d\d-\d\d)\s*\|\s*(.+?)\s*", row)
            if not found:
                raise UserMistake(f"I cannot read this line: {row[:80]}")
            record.append({"id": f"L{len(record) + 1:02d}", "date": found[1], "text": found[2]})
    if not record or len(record) > 100:
        raise UserMistake("Please write between 1 and 100 lines.")
    answers = check_patient({"record": record, "request_date": inputs["date"]})
    names = {r["id"]: r["rule"] for r in RULES}
    rows = [[names[r], ICON[a["status"]], a["why"], a["quote"]] for r, a in answers.items()]
    todo = [names[r] for r, a in answers.items() if a["status"] != "met"]
    if todo:
        end = {"type": "text", "look": "warn", "text": "NOT READY. Still needed:\n- "
               + "\n- ".join(todo)}
    else:
        proof = "\n".join(f'- {names[r]}: "{a["quote"]}" ({a["line_id"]})'
                          for r, a in answers.items())
        end = {"type": "text", "look": "good", "text": "DRAFT LETTER. A human must read and "
               "sign it.\n\nRequest: MRI of the lower back.\nProof for each rule:\n" + proof}
    return {"blocks": [{"type": "table", "head": ["Rule", "Result", "Why", "Proof"],
                        "rows": rows}, end]}
