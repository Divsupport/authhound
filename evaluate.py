"""The exam. Compare the answers with the right answers.
Run:  uv run evaluate.py baseline      or      uv run evaluate.py ai 0 20
The two numbers mean: from patient 0 up to patient 20.
The home page shows the score on patients the app had never seen:
      PATIENTS=patients_new.json uv run evaluate.py ai"""
import json
import os
import sys

import baseline

which = sys.argv[1] if len(sys.argv) > 1 else "baseline"
start = int(sys.argv[2]) if len(sys.argv) > 2 else 0
end = int(sys.argv[3]) if len(sys.argv) > 3 else 60
if which == "ai":
    from check import check_patient
else:
    check_patient = baseline.check_patient

right = dangerous = unclear = total = 0
for patient in json.load(open(os.getenv("PATIENTS") or "patients.json"))[start:end]:
    answers = check_patient(patient)
    for rule_id, truth in patient["truth"].items():
        said = answers[rule_id]["status"]
        total += 1
        if said != truth["status"]:
            print("WRONG", patient["id"], rule_id, "| said:", said, "| truth:", truth["status"])
        right += said == truth["status"]
        unclear += said == "unclear"
        # the worst mistake: we say "met" but the proof is not there
        dangerous += said == "met" and truth["status"] == "missing"

print(f"{which}: {total} questions")
print(f"  Right answers:      {right / total:.1%}")
print(f"  Dangerous mistakes: {dangerous / total:.1%}   (said met, but it was missing)")
print(f"  Sent to a human:    {unclear / total:.1%}")
