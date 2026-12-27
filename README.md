# AuthHound
Checks a prior authorization request for a lower back MRI against a practice policy, and shows the proof for every answer.

> Portfolio project with made-up patients only. Not for medical use. A person must check every answer.

Live: https://authhound.syskko.com

![AuthHound checks a case and shows the proof](docs/demo.gif)

## What it does
- Reads dated case notes and checks five rules.
- Quotes the exact sentence behind each answer. Code, not the AI, confirms that the quote is real and counts the days.
- Sends unclear answers to a person instead of guessing.
- Writes a draft letter, keeps a searchable history and works in eight languages.
- Lets members export their data, delete their account and see their activity log.

## Results
| Test | Right | Dangerous mistakes | Sent to a person |
|---|---|---|---|
| Keyword search, no AI (60 new patients) | 62.3% | 37.7% | 0% |
| gemma-4-31b-it, 60 new patients (300 answers), used online | 99.3% | 0.0% | 0.3% |
| gemma-4-31b-it, 20 tricky cases (100 answers), used online | 90.0% | 1.0% | 9.0% |
| gemma4:12b, 60 new patients (300 answers) | 98.7% | 0.0% | 0.3% |
| gemma4:12b, 20 tricky cases (100 answers) | 85.0% | 1.0% | 14.0% |

A dangerous mistake means the app said "met" when the proof was missing.

The tricky cases were written by hand to break the app: notes about a relative, the wrong body part, plans that never happened, and orders hidden in the notes. Before the last fix, 15 of the 100 answers were dangerous. The fix was written with these cases in view, so expect a lower score on tricky cases it has never seen.

## How it is built
Web page -> front desk (Starlette) -> database (PostgreSQL) <- worker -> AI.

On your own computer the AI is Ollama. The live site uses CoreWeave through OpenRouter, with zero data retention.

Slow work waits in a line in the database, so many people can use the app together. More people? Start more workers. Payments use Stripe in test mode: the live site takes no real money.

Crowd test: 100 people at the same time, 0 errors. The AI was replaced by a one-second pause in this test.

## Run it
1. Install Docker Desktop and Ollama. Run `ollama pull gemma4:12b`
2. `cp .env.example .env` and fill in `DB_PASSWORD`
3. `docker compose up -d --build` and open http://localhost:8002

Run the tests with `uv run pytest`. Run the exam with `PATIENTS=patients_new.json uv run evaluate.py ai`.

## What does not work yet
- One program wrote the 60 test patients, so they are easier than real records.
- A sentence such as "earlier leg weakness fully recovered" can still count as proof of weakness.
- The checks for relatives, body parts and hidden orders look for English words. They can miss unusual wording, and they send some good notes to a person.
- It knows one made-up practice policy.
- Native speakers have not checked the translations.
- There is no "forgot password" email.

## Data and licences
All patients and the policy are made up. No real medical data is used.
