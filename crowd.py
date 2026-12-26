"""crowd.py - pretend that many people use the app at the same time.
Run:  uv run crowd.py 100
The app must be in pretend mode (PRETEND_SECONDS=2), so no real AI and no cost."""
import sys
import threading
import time
import uuid

import requests

import job

PEOPLE = int(sys.argv[1]) if len(sys.argv) > 1 else 100
SITE = sys.argv[2] if len(sys.argv) > 2 else "http://localhost:8000"
SAMPLE = {"file": None, "checkbox": "yes", "number": "3"}
page_times, signup_times, job_times, errors = [], [], [], []
gate = threading.Barrier(PEOPLE)


def call(person, method, path, times=None, **more):
    start = time.time()
    reply = person.request(method, SITE + path, timeout=60, **more)
    (page_times if times is None else times).append(time.time() - start)
    if not reply.ok:
        raise RuntimeError(f"{path}: {reply.status_code} {reply.text[:100]}")
    return reply.json()


def one_person():
    person = requests.Session()
    try:
        call(person, "POST", "/api/signup", json={
            "email": f"{uuid.uuid4().hex}@example.com", "password": "crowd-test-1", "terms": True}, times=signup_times)
        action, info = next(iter(job.ACTIONS.items()))
        data, files = {"action": action}, {}
        for f in info["fields"]:
            if f["type"] == "file":
                files[f["name"]] = ("test.bin", b"x" * 50_000)
            else:
                data[f["name"]] = (f.get("start") or SAMPLE.get(f["type"])
                                   or (f.get("options") or ["hello world"])[0])
        gate.wait(timeout=120)                       # everybody presses the button together
        start = time.time()
        number = call(person, "POST", "/api/jobs", data=data, files=files or {"x": ("", b"")})["id"]
        while True:
            row = call(person, "GET", f"/api/jobs/{number}")
            if row["status"] in ("done", "failed"):
                break
            time.sleep(1.5)
        if row["status"] == "failed":
            raise RuntimeError(row["error"])
        job_times.append(time.time() - start)
    except Exception as error:
        errors.append(str(error))
        gate.abort()


team = [threading.Thread(target=one_person) for _ in range(PEOPLE)]
for t in team:
    t.start()
for t in team:
    t.join()

page_times.sort()
job_times.sort()
print(f"People:                 {PEOPLE}")
print(f"Finished jobs:          {len(job_times)}")
print(f"Errors:                 {len(errors)}", *sorted(set(errors))[:3])
print(f"Page speed, most (95%): {page_times[int(len(page_times) * .95)]:.2f} s or faster")
print(f"New account, slowest:   {max(signup_times, default=0):.2f} s  (strong passwords take time on purpose)")
if job_times:
    print(f"First job ready after:  {job_times[0]:.1f} s")
    print(f"Last job ready after:   {job_times[-1]:.1f} s")
