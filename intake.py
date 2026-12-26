"""intake.py - checks a new case before it is saved. No database here, so it is easy to test."""
import re

import settings
from job import MOST_NOTES, UserMistake, real_date

MOST_LETTERS = settings.PRODUCT["limits"]["characters_per_case"]

# Things that point to a real person. This is a safety net: it cannot find every name.
PERSONAL = [re.compile(pattern, flags) for pattern, flags in [
    (r"[\w.+-]+@[\w-]+\.\w+", 0),                                                  # email
    (r"(?:\+|\b00)\d[\d .()-]{7,}\d", 0),                                          # +33 6 12 34 56 78
    (r"\b0\d(?:[ .-]?\d\d){4}\b", 0),                                             # 06 12 34 56 78
    (r"(?<!\d)\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}\b", 0),                             # (555) 123-4567
    (r"\b[12] ?\d\d ?[01]\d ?\d[\dAB] ?\d{3} ?\d{3}(?: ?\d\d)?\b", 0),          # French social security number
    (r"\d{7,}", 0),                                                                # any long number
    (r"\b(?:Mr|Mrs|Ms|Mme|Mlle|Herr|Frau|Sra?|Sig(?:\.ra)?)\.? [A-Z]", 0),          # Mrs Smith
    (r"\b(?:date of birth|born on|d\.?o\.?b\b|née? le|geboren am|nacid[oa] el|nascid[oa] em|nat[oa] il)", re.I),
    (r"出生日期|出生于|身份证|تاريخ الميلاد", 0),
    (r"\b(?:mrn|nhs (?:number|no)|patient (?:name|id|number|no)|nom du patient|patientenname)\b", re.I)]]


def personal(text):
    """Does this look like it is about a real person?"""
    text = re.sub(r"\b\d{4}-\d\d-\d\d\b", "", text)          # dates of care are fine
    return any(pattern.search(text) for pattern in PERSONAL)


def text_of(value):
    """One tidy line. A hidden line break could otherwise pretend to be another note."""
    return " ".join(value.split()) if isinstance(value, str) else ""


def clean_case(data):
    """Give back a case that is safe to save, or say exactly what is wrong and where."""
    reference, asked = text_of(data.get("reference")), text_of(data.get("date"))
    if not re.fullmatch(r"[\w ./-]{0,40}", reference) or personal(reference):
        raise UserMistake("reference")
    if not real_date(asked) or not "1900" < asked < "2100":
        raise UserMistake("date")
    notes, sent = [], data.get("notes")
    for number, note in enumerate(sent if isinstance(sent, list) else [], 1):
        note = note if isinstance(note, dict) else {}
        day, text = text_of(note.get("date")), text_of(note.get("text"))
        if not day and not text:                              # an empty row: skip it
            continue
        if not text or not real_date(day) or day < "1900":
            raise UserMistake("note", number=number)
        if day > asked:
            raise UserMistake("future", number=number)
        if personal(text):
            raise UserMistake("identifier", number=number)
        notes.append({"date": day, "text": text})
    if not notes:
        raise UserMistake("empty")
    if len(notes) > MOST_NOTES:
        raise UserMistake("limit", count=MOST_NOTES)
    if sum(len(note["text"]) for note in notes) > MOST_LETTERS:
        raise UserMistake("length", count=MOST_LETTERS)
    if data.get("synthetic") is not True:
        raise UserMistake("synthetic")
    return {"reference": reference, "date": asked, "notes": notes}
