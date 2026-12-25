"""The silly robot. It only looks for words. Our AI must beat it."""
WORDS = {"R1": ["back pain", "lumbar pain"], "R2": ["physiotherapy"],
         "R3": ["reflex", "weakness"], "R4": ["x-ray lumbar"],
         "R5": ["safety questionnaire"]}


def check_patient(patient):
    everything = " ".join(line["text"].lower() for line in patient["record"])
    answers = {}
    for rule, words in WORDS.items():
        found = any(word in everything for word in words)
        answers[rule] = {"status": "met" if found else "missing", "line_id": "",
                         "quote": "", "why": "word search"}
    return answers