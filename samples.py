"""samples.py - prepares the made-up cases on the home page. The same day counting as the real check."""
import json
from datetime import date
from pathlib import Path

HERE = Path(__file__).parent
CASES = json.loads((HERE / "config" / "samples.json").read_text(encoding="utf-8"))
ASKED = "2026-12-01"                       # the request date of every sample
RULES = json.loads((HERE / "checklist.json").read_text(encoding="utf-8"))


def days_between(first, last):
    return (date.fromisoformat(last) - date.fromisoformat(first)).days


def judge(rule, proof, note, t):
    """Is this rule supported? Give back the status and the reason."""
    if not note:
        return "missing", t("report.no_citation")
    if not rule["min_days"]:
        return "met", t("report.reason.citation_confirmed")
    days, minimum = days_between(proof["first_date"], proof["last_date"]), rule["min_days"]
    if days < minimum:
        return "missing", t("report.reason.duration_short", days=days, minimum=minimum)
    return "met", t("report.reason.duration_met", days=days, minimum=minimum)


def prepare(t, day):
    """Every sample case, ready for the page. t gives the words and day writes a date."""
    ready = []
    for case in CASES:
        notes = [{"iso": n["date"], "date": day(n["date"]), "text": n["text"], "rules": []}
                 for n in case["notes"]]
        rules = []
        for number, rule in enumerate(RULES, 1):
            proof = case["proof"][rule["id"]]
            note = next((n for n in notes if proof["quote"] and proof["quote"] in n["text"]), None)
            status, reason = judge(rule, proof, note, t)
            if note:
                note["rules"].append(number)
            rules.append({"id": rule["id"], "status": status, "reason": reason, "quote": proof["quote"],
                          "name": t("policy." + rule["id"].lower(), weeks=rule["min_days"] // 7),
                          "line": notes.index(note) + 1 if note else None,
                          "date": note["date"] if note else ""})
        ready.append({"key": case["key"], "notes": notes, "rules": rules,
                      "met": sum(rule["status"] == "met" for rule in rules)})
    return ready
