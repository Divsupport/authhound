"""report.py - turns a saved job into a report page. Codes go in, the reader's own language comes out."""
import json
import re
from datetime import timedelta

import job
import settings

RULES = {rule["id"]: rule for rule in job.RULES}
STATES = {"waiting": "queued", "working": "running", "failed": "failed"}


def outcome(findings):
    """One word for the whole report. "review" comes first: a person must look."""
    found = {finding["status"] for finding in findings}
    if not findings or "unclear" in found:
        return "review"
    return "incomplete" if "missing" in found else "ready"


def upgrade(result, notes):
    """Older reports saved English sentences. Turn them into codes."""
    if "findings" in result:
        return result["findings"]
    names = {rule["rule"]: rule_id for rule_id, rule in RULES.items()}
    table = next((block for block in result.get("blocks", []) if block["type"] == "table"), {"rows": []})
    findings = []
    for name, answer, why, quote in table["rows"]:
        status = next((word for word in ("met", "missing") if answer.endswith(word)), "unclear")
        days = [int(number) for number in re.findall(r"\d+", why)]
        if len(days) == 2:
            reason, numbers = "duration_met" if status == "met" else "duration_short", dict(
                zip(("days", "minimum"), days))
        else:
            reason, numbers = {"met": "citation_confirmed", "missing": "no_citation"}.get(
                status, "dates_unreadable" if "dates" in why else "citation_unconfirmed"), {}
        if reason in ("no_citation", "citation_unconfirmed"):
            quote = ""
        line = next((note["id"] for note in notes if quote and quote.lower() in note["text"].lower()), "")
        if name in names:
            findings.append({"rule": names[name], "status": status, "reason": reason, "numbers": numbers,
                             "line_id": line, "quote": quote})
    return findings


def explain(found, t):
    if found["reason"] == "no_citation":
        return t("report.no_citation")
    return t("report.reason." + found["reason"], **found["numbers"])


def why_failed(error, t):
    """The database keeps {"code": "line", "numbers": {"number": 3}}"""
    try:
        saved = json.loads(error)
        return t("intake.error." + saved["code"], **saved["numbers"])
    except (KeyError, TypeError, ValueError):
        return t("report.error")


def prepare(row, t, day):
    """Everything the report page needs, in one language."""
    try:
        record = job.notes_of(row["inputs"])
    except job.UserMistake:
        record = []
    notes = [{"id": n["id"], "iso": n["date"], "date": day(n["date"]), "text": n["text"], "rules": []}
             for n in record]
    asked = row["inputs"].get("date", "")
    page = {"id": row["id"], "reference": row["inputs"].get("reference", ""), "state": STATES.get(row["status"]), "before": row["before"], "notes": notes,
            "asked": day(asked) if job.real_date(asked) else "", "rules": [], "met": 0, "letter": "",
            "expires": day((row["created"] + timedelta(days=settings.KEEP["case_days"])).date().isoformat()),
            "error": why_failed(row["error"], t) if row["status"] == "failed" else ""}
    if row["status"] != "done":
        return page
    findings = upgrade(row["result"], record)
    for number, found in enumerate(findings, 1):
        note = next((n for n in notes if n["id"] == found["line_id"]), None)
        if note:
            note["rules"].append(number)
        page["rules"].append({
            "status": found["status"], "quote": found["quote"],
            "name": t("policy." + found["rule"].lower(), weeks=RULES[found["rule"]]["min_days"] // 7),
            "reason": explain(found, t),
            "source": t("report.source", line=notes.index(note) + 1, date=note["date"]) if note else ""})
    page["state"] = outcome(findings)
    page["met"] = sum(rule["status"] == "met" for rule in page["rules"])
    if page["state"] == "ready":
        proof = "\n".join(f'- {rule["name"]}: "{rule["quote"]}" ({rule["source"]})' for rule in page["rules"])
        page["letter"] = t("letter.body", service=t("home.preview.title"), date=page["asked"], evidence=proof)
    return page
