"""Invent 60 pretend patients. We invent them, so we KNOW the right answers."""
import json
import random
from datetime import date, timedelta

random.seed(7)  # same "random" patients every time
REQUEST = date(2026, 12, 1)


def day(days_ago):
    return REQUEST - timedelta(days=days_ago)


def make_patient(number):
    lines, truth = [], {}

    def add(days_ago, text):
        lines.append({"date": str(day(days_ago)), "text": text})
        return text

    def remember(rule, ok, quote="", first="", last=""):
        truth[rule] = {"status": "met" if ok else "missing", "quote": quote,
                       "first_date": str(first), "last_date": str(last)}

    # R1: how long is the pain?
    pain = random.choice([20, 30, 70, 90, 120, 150])
    start = day(pain)
    text = add(pain - 5, random.choice([
        f"Low back pain since {start}, going down the left leg.",
        f"Reports lumbar pain. It began on {start} after lifting a box."]))
    remember("R1", pain >= 42, text, start, REQUEST)

    # R2: how much physiotherapy?
    weeks = random.choice([0, 2, 4, 6, 7, 8])
    if weeks == 0:
        text = add(10, "Referred to physiotherapy. Patient has not started yet.")
        remember("R2", False)
    else:
        first, last = day(weeks * 7 + 3), day(3)
        text = add(2, f"Physiotherapy report: sessions from {first} to {last}.")
        remember("R2", weeks >= 6, text, first, last)

    # R3: nerve sign
    ok = random.random() < 0.6
    text = add(15, random.choice(["Exam: reduced left ankle reflex.",
                                  "Exam: mild weakness lifting the right foot."])
               if ok else "Exam: strength and reflexes normal in both legs.")
    remember("R3", ok, text if ok else "")

    # R4: X-ray
    ok = random.random() < 0.6
    text = add(25, "X-ray lumbar spine done. No fracture seen."
               if ok else "X-ray lumbar spine ordered. Appointment not booked.")
    remember("R4", ok, text if ok else "")

    # R5: safety form
    ok = random.random() < 0.7
    text = add(4, "MRI safety questionnaire completed and signed."
               if ok else "MRI safety questionnaire given to patient to take home.")
    remember("R5", ok, text if ok else "")

    # lines that do not matter, to make it harder
    for text in random.sample(["Blood pressure 124/78.", "Flu vaccine given.",
                               "Asked about sleep. Sleeps 6 hours.",
                               "X-ray of left wrist in childhood, healed.",
                               "Prefers appointments in the morning."], 3):
        add(random.randint(1, 200), text)

    lines.sort(key=lambda line: line["date"])
    for i, line in enumerate(lines, 1):
        line["id"] = f"L{i:02d}"
    return {"id": f"P{number:03d}", "request_date": str(REQUEST),
            "record": lines, "truth": truth}


if __name__ == "__main__":
    patients = [make_patient(n) for n in range(1, 61)]
    json.dump(patients, open("patients.json", "w"), indent=1)
    print("Made", len(patients), "patients and", len(patients) * 5, "right answers.")
    for line in patients[0]["record"]:
        print(line["id"], line["date"], line["text"])