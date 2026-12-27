# AuthHound

[![tests](https://github.com/Divsupport/authhound/actions/workflows/test.yml/badge.svg)](https://github.com/Divsupport/authhound/actions/workflows/test.yml)

Before some scans, a clinic must show the insurer that the patient meets its rules. This is called prior authorization. AuthHound reads the case notes, checks each rule, quotes the sentence that proves it and lists what is still missing.

**Try it: https://authhound.syskko.com** (choose "Open the sandbox", then a demo workspace; no account needed)

> Portfolio project with made-up patients only. Not for medical use. A person must check every answer.

![AuthHound checks a case and shows the proof](docs/demo.gif)

## Main idea: the AI finds, the code decides

A language model can invent a quote or count days wrongly, so it never has the last word.

1. For each rule, the AI looks for one sentence and its dates, and fills in a fixed form.
2. Plain Python checks that the quote really is in that note.
3. Python checks that the note is about this rule and this patient, not a relative or another body part.
4. Python counts the days itself.
5. If a quote or date cannot be confirmed, the answer is "unclear" and a person must look.

The rules are in [`checklist.json`](checklist.json) and the checks are in [`check.py`](check.py).

## Results

Each test compares the app with answers known in advance.

| Test | Right | Dangerous mistakes | Sent to a person |
|---|---|---|---|
| Keyword search, no AI (60 new patients) | 62.3% | 37.7% | 0% |
| **gemma-4-31b-it, 60 new patients (300 answers), used online** | **99.3%** | **0.0%** | **0.3%** |
| gemma-4-31b-it, 20 tricky cases (100 answers), used online | 90.0% | 1.0% | 9.0% |
| gemma4:12b on a Mac, 60 new patients (300 answers) | 98.7% | 0.0% | 0.3% |
| gemma4:12b on a Mac, 20 tricky cases (100 answers) | 85.0% | 1.0% | 14.0% |

A dangerous mistake means the app said "met" when the proof was missing.

The tricky cases were written by hand to break the app: notes about a relative, the wrong body part, plans that never happened, and orders hidden in the notes. Before the last fix, 15 of the 100 answers were dangerous with the 12b model. The fix was written with these cases in view, so expect a lower score on tricky cases it has never seen.

## What it can do

**Cases**
- Type notes one by one, paste many at once, or load one of three samples.
- See a report with the proof beside each rule and a list of missing items.
- Download a draft letter once every rule is met.
- Search and filter earlier cases.

**Accounts**
- Create an account, or open a demo workspace that is deleted after 24 hours.
- Two plans: Sandbox (free, 3 checks a day) and Professional (€49 a month, 50 checks a day).
- Payments use Stripe in test mode, so the site takes no real money.
- Change the password, export all data, see recent activity or delete the account.

**Languages**
- English, French, Spanish, German, Portuguese, Italian, Chinese and Arabic, with a right-to-left layout for Arabic.

## How it is built

```mermaid
flowchart LR
    B[Browser] --> C[Caddy, HTTPS]
    C --> W[Web app, Starlette]
    W --> D[(PostgreSQL)]
    K[Worker] --> D
    K --> A[AI model]
    W --> S[Stripe, test mode]
```

| Part | What it does |
|---|---|
| Web app | Shows the pages and saves new cases. It never waits for the AI. |
| PostgreSQL | Keeps accounts, cases and the waiting line. |
| Worker | Takes the next case and checks it. Two workers can never take the same case (`FOR UPDATE SKIP LOCKED`). A case is tried up to three times. |
| AI | Ollama on your own computer. The live site uses CoreWeave through OpenRouter, with zero data retention. |
| Settings | Prices, limits and storage times are in one file, [`config/product.json`](config/product.json), so all pages show the same numbers. |

Built with Python 3.12, Starlette, Jinja2, Babel, Pydantic, PostgreSQL 17, Docker Compose and plain JavaScript.

**Crowd test:** 100 people at the same time, 0 errors. The AI was replaced by a one-second pause in this test.

## Security and privacy

- Passwords are stored only as scrypt hashes. Easy ones are refused.
- The database keeps only a hash of each session token, not the token itself.
- The browser runs only the scripts written for the page (Content Security Policy).
- Requests that change something are refused when they come from another website.
- Sign-ins, new accounts and checks are limited to stop abuse.
- Payment messages must carry a valid Stripe signature. Card numbers never reach this app.
- The activity log never contains notes, quotes, emails or passwords.
- Cases are deleted after 30 days and backups after 7 days.
- The app does not run as root in its container.

No outside security expert has reviewed it.

## Run it on your computer

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/) and [Ollama](https://ollama.com).

```bash
ollama pull gemma4:12b
git clone https://github.com/Divsupport/authhound.git
cd authhound
cp .env.example .env
docker compose up -d --build
```

Then open http://localhost:8002. Payments stay off until you add Stripe test keys to `.env`.

## Test it

You need [uv](https://docs.astral.sh/uv/). The tests need no AI and no database, and GitHub runs them after every push.

```bash
uv run pytest
```

Run the exams yourself:

```bash
PATIENTS=patients_new.json uv run evaluate.py baseline
PATIENTS=patients_new.json uv run evaluate.py ai
PATIENTS=patients_hard.json uv run evaluate.py ai
```

## Look after a server

| Script | What it does |
|---|---|
| `update.sh` | Gets the new code, makes a backup, rebuilds the app and checks that it is awake |
| `backup.sh` | Saves the database and deletes copies older than 7 days |
| `bring_home.sh` | Copies the newest backup to your own computer and checks that it can be read |
| `admin.py` | Shows simple numbers or sets a new password for a member |

## Where things are

| Files | What is inside |
|---|---|
| `check.py`, `ai.py`, `checklist.json`, `policy.txt` | The checking, the AI and the rules |
| `web.py`, `pages.py`, `templates/`, `locales/` | The website and its eight languages |
| `worker.py`, `job.py`, `db.py` | The slow work and the database |
| `accounts.py`, `safety.py`, `limits.py`, `activity.py`, `pay.py` | Sign-in, protection, limits, the log and payments |
| `evaluate.py`, `baseline.py`, `patients*.json` | The exams and their made-up patients |
| `test_*.py` | The automatic tests |

## What does not work yet

- One program wrote the 60 test patients, so they are easier than real records.
- It knows one made-up policy, for an MRI of the lower back.
- A sentence such as "earlier leg weakness fully recovered" can still count as proof of weakness.
- The checks for relatives, body parts and hidden orders look for English words. They can miss unusual wording, and they send some good notes to a person.
- Native speakers have not checked the translations.
- There is no "forgot password" email.

## Data

All patients and the policy are made up. No real medical data is used.
