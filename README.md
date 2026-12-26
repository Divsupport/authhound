# AuthHound 🐕
Checks insurance rules against a pretend patient record and shows the proof.

Live: https://authhound.YOUR-DOMAIN.com

![demo](docs/demo.gif)

> Demo with pretend patients only. Not for medical use.

## Results
| Version | Right | Dangerous mistakes | Seconds per answer |
|---|---|---|---|
| Simple robot, no AI (60 patients) | 60.7% | 39.3% | almost 0 |
| gemma4:12b (60 patients) | 99.7% | 0.3% | 1.7 |
| qwen3.5:4b, smaller AI (20 patients) | 93.0% | 7.0% | 1.3 |

A dangerous mistake means the app said "met" when the proof was missing.

## How it is built
Web page -> front desk (Starlette) -> database (PostgreSQL) <- workers -> AI.
Slow work waits in a line in the database, so many people can use the app together.
More people? Start more workers. Payments use Stripe.

Crowd test: 100 people pressed the button together, 0 errors.

## Run it
1. Install Docker Desktop and Ollama. Run `ollama pull gemma4:12b`
2. `cp .env.example .env`
3. `docker compose up --build` and open http://localhost:8002

## What does not work yet
- The pretend patients are easy, because one program wrote them all. Real records are messier.
- The AI can quote a real sentence that proves the wrong thing. It happened once in 300 questions.
- It knows only one practice policy. A human must check every answer.

## Data and licences
All patients and the policy are made up. No real medical data is used.
