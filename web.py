"""web.py - the front desk. It greets people and writes down jobs. It never does slow work."""
import hashlib
import os
import re
import secrets
from pathlib import Path
from urllib.parse import quote

from psycopg.types.json import Jsonb
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.responses import (FileResponse, HTMLResponse, JSONResponse, PlainTextResponse,
                                 RedirectResponse, Response)
from starlette.routing import Route

import db
import job
import pages
import pay
import report
import settings

# prices and limits come from config/product.json
FREE = settings.PLANS["sandbox"]["checks_per_day"]
PRO = settings.PLANS["professional"]["checks_per_day"]
EXTRA = settings.extra_checks()                       # only on your own computer
SESSION_DAYS = settings.KEEP["session_days"]
EVERYBODY = int(os.getenv("ALL_PER_DAY") or 500)      # all members together: guards your bill
MAX_MB = int(os.getenv("MAX_MB") or 20)
SAFE_COOKIE = pay.SITE.startswith("https")
HERE = Path(__file__).parent
PRIVATE = {"Cache-Control": "no-store", "X-Robots-Tag": "noindex"}   # pages about one member


def answer(data, status=200):
    return JSONResponse(data, status)


def problem(text, status=400):
    return JSONResponse({"error": text}, status)


# ---------- passwords and the "who are you" cookie ----------

def scramble(password, salt=None):
    """Never keep a real password. Keep a scrambled one that cannot be unscrambled."""
    salt = salt or secrets.token_hex(16)
    mess = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1)
    return f"{salt}:{mess.hex()}"


def short(token):
    return hashlib.sha256(token.encode()).hexdigest()


def who(request):
    """Look at the cookie and find the member. None = a stranger."""
    token = request.cookies.get("session", "")
    return db.one("""SELECT u.* FROM users u JOIN sessions s ON s.user_id = u.id
                     WHERE s.token = %s AND s.ends > now()""", short(token)) if token else None


def let_in(user_id):
    token = secrets.token_urlsafe(32)
    db.do("INSERT INTO sessions VALUES (%s, %s, now() + make_interval(days => %s))",
          short(token), user_id, SESSION_DAYS)
    reply = answer({"ok": True})
    reply.set_cookie("session", token, max_age=SESSION_DAYS * 86400, httponly=True,
                     secure=SAFE_COOKIE, samesite="lax")
    return reply


def too_often(key, limit, minutes):
    """Stops robots that try again and again."""
    db.do("INSERT INTO hits (who) VALUES (%s)", key)
    row = db.one("SELECT count(*) AS n FROM hits WHERE who = %s "
                 "AND at > now() - make_interval(mins => %s)", key, minutes)
    return row["n"] > limit


def takes_json(work):
    """Read the message first, then do the work in a side thread so nobody waits."""
    async def handler(request):
        try:
            data = await request.json()
            assert isinstance(data, dict)
        except (ValueError, AssertionError):
            return problem("I could not read that message.")
        return await run_in_threadpool(work, request, data)
    return handler


def signup(request, data):
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) or len(email) > 200:
        return problem("Please write a real email address.")
    if not 8 <= len(password) <= 200:
        return problem("The password needs at least 8 letters.")
    if too_often("signup " + request.client.host, int(os.getenv("SIGNUPS_PER_HOUR") or 10), 60):
        return problem("Too many new accounts from your place. Try again later.", 429)
    row = db.one("INSERT INTO users (email, password) VALUES (%s, %s) "
                 "ON CONFLICT DO NOTHING RETURNING id", email, scramble(password))
    if not row:
        return problem("This email already has an account. Please log in.")
    return let_in(row["id"])


def login(request, data):
    email = str(data.get("email", "")).strip().lower()[:200]
    password = str(data.get("password", ""))[:200]
    if too_often("login " + email, 10, 15) or too_often("login " + request.client.host, 50, 15):
        return problem("Too many tries. Wait 15 minutes.", 429)
    user = db.one("SELECT * FROM users WHERE email = %s", email)
    kept = user["password"] if user else scramble("nobody")   # same speed for strangers
    same = secrets.compare_digest(scramble(password, kept.split(":")[0]), kept)
    if not user or not same:
        return problem("Wrong email or password.", 401)
    return let_in(user["id"])


def logout(request):
    db.do("DELETE FROM sessions WHERE token = %s", short(request.cookies.get("session", "")))
    reply = answer({"ok": True})
    reply.delete_cookie("session")
    return reply


# ---------- jobs ----------

def used_today(line, user_id=None):
    """Broken jobs do not count."""
    sql = "SELECT count(*) AS n FROM jobs WHERE created >= date_trunc('day', now()) "
    if user_id:
        return line.execute(sql + "AND status <> 'failed' AND user_id = %s",
                            (user_id,)).fetchone()["n"]
    return line.execute(sql).fetchone()["n"]


def me(request):
    user = who(request)
    about = {"name": job.NAME, "color": job.COLOR, "tagline": job.TAGLINE,
             "warning": job.WARNING, "price": job.PRICE, "actions": job.ACTIONS,
             "free": FREE, "pro": PRO, "can_pay": pay.READY, "max_mb": MAX_MB,
             "cards": hasattr(job, "CARDS")}
    if not user:
        return answer({"app": about, "user": None})
    with db.pool.connection() as line:
        used = used_today(line, user["id"])
    limit = (PRO if user["plan"] == "pro" else FREE) + EXTRA
    return answer({"app": about, "user": {"email": user["email"], "plan": user["plan"],
                                          "left": max(0, limit - used)}})


async def new_job(request):
    if int(request.headers.get("content-length") or 0) > (MAX_MB + 1) * 1024 * 1024:
        return problem(f"This is too big. The limit is {MAX_MB} MB.", 413)
    user = await run_in_threadpool(who, request)
    if not user:
        return problem("Please log in first.", 401)
    inputs, files = {}, []
    async with request.form(max_files=5, max_fields=20, max_part_size=400_000) as form:
        action = str(form.get("action", ""))
        if action not in job.ACTIONS:
            return problem("I do not know this action.")
        for field in job.ACTIONS[action]["fields"]:
            name, value = field["name"], form.get(field["name"])
            if field["type"] == "file":
                data = await value.read() if hasattr(value, "read") else b""
                if data:
                    files.append((name, os.path.basename(value.filename or "file")[-100:], data))
                elif field.get("must"):
                    return problem(f'Please add: {field["label"]}')
            else:
                value = str(value or "").strip()
                if field.get("must") and not value:
                    return problem(f'Please fill in: {field["label"]}')
                if field["type"] == "choice" and value not in field["options"]:
                    return problem(f'Please choose: {field["label"]}')
                inputs[name] = value[:field.get("max", 20000)]
    return await run_in_threadpool(save_job, user, action, inputs, files)


def save_job(user, action, inputs, files):
    pro = user["plan"] == "pro"
    limit = (PRO if pro else FREE) + EXTRA
    with db.pool.connection() as line:
        # lock this member's row: two clicks at the same time cannot cheat the limit
        line.execute("SELECT 1 FROM users WHERE id = %s FOR UPDATE", (user["id"],))
        if used_today(line, user["id"]) >= limit:
            return problem(f"You used your {limit} jobs for today. Come back tomorrow"
                           + ("." if pro else ", or go Pro."), 429)
        if used_today(line) >= EVERYBODY:
            return problem("The app is very busy today. Please come back tomorrow.", 503)
        new = line.execute("INSERT INTO jobs (user_id, action, inputs, urgent) "
                           "VALUES (%s, %s, %s, %s) RETURNING id",
                           (user["id"], action, Jsonb(inputs), pro)).fetchone()["id"]
        for field, name, data in files:
            line.execute("INSERT INTO files (job_id, side, field, name, data) "
                         "VALUES (%s, 'in', %s, %s, %s)", (new, field, name, data))
    return answer({"id": new})


def see_job(request):
    user = who(request)
    row = user and db.one("""SELECT id, action, status, error,
        (SELECT count(*) FROM jobs b WHERE b.status = 'waiting' AND b.id < a.id) AS before
        FROM jobs a WHERE id = %s AND user_id = %s""", request.path_params["id"], user["id"])
    if not row:
        return problem("Not found.", 404)
    row["files"] = db.many("SELECT id, name FROM files WHERE job_id = %s AND side = 'out' "
                           "ORDER BY id", row["id"])
    return answer(row)


def my_jobs(request):
    user = who(request)
    if not user:
        return problem("Please log in first.", 401)
    rows = db.many("SELECT id, action, status, created FROM jobs WHERE user_id = %s "
                   "ORDER BY id DESC LIMIT 20", user["id"])
    return answer([{**r, "created": r["created"].isoformat()} for r in rows])


def download(request):
    user = who(request)
    row = user and db.one("""SELECT f.name, f.data FROM files f JOIN jobs j ON j.id = f.job_id
        WHERE f.id = %s AND j.user_id = %s AND f.side = 'out'""",
                          request.path_params["id"], user["id"])
    if not row:
        return problem("Not found.", 404)
    return Response(bytes(row["data"]), media_type="application/octet-stream", headers={
        "Content-Disposition": "attachment; filename*=UTF-8''" + quote(row["name"])})


# ---------- money ----------

def go_pay(request):
    user = who(request)
    if not user:
        return problem("Please log in first.", 401)
    if not pay.READY:
        return problem("Payments are not switched on yet.")
    return answer({"url": pay.manage_page(user) if user["plan"] == "pro" else pay.pay_page(user)})


async def stripe_says(request):
    body = await request.body()
    if not pay.READY or not pay.really_from_stripe(body, request.headers.get(
            "stripe-signature", "")):
        return problem("Not from Stripe.")
    thing = (await request.json())["data"]["object"]
    if thing.get("customer"):
        await run_in_threadpool(pay.refresh_plan, thing["customer"])
    return answer({"ok": True})


def delete_me(request, data):
    user = who(request)
    if not user:
        return problem("Please log in first.", 401)
    kept = user["password"]
    if scramble(str(data.get("password", ""))[:200], kept.split(":")[0]) != kept:
        return problem("Wrong password.", 401)
    pay.stop_paying(user)                                  # first stop the payments
    db.do("DELETE FROM users WHERE id = %s", user["id"])   # jobs and files go too
    return answer({"ok": True})


# ---------- pages ----------

def workspace(request):
    return FileResponse(HERE / "page.html", headers={"X-Robots-Tag": "noindex"})


def find_report(request, language):
    """Only the owner can open a report. Everybody else gets "not found"."""
    user = who(request)
    row = user and db.one("""SELECT id, status, inputs, result, error, created,
        (SELECT count(*) FROM jobs b WHERE b.status = 'waiting' AND b.id < a.id) AS before
        FROM jobs a WHERE id = %s AND user_id = %s""", request.path_params["id"], user["id"])
    tools = pages.tools(language)
    return user, row and report.prepare(row, tools["t"], tools["day"])


def report_page(language):
    def view(request):
        user, found = find_report(request, language)
        if not user:
            return RedirectResponse("/app", 302, headers=PRIVATE)
        number = request.path_params["id"]
        html = pages.draw("report" if found else "not_found", language, user=user, report=found,
                          place=lambda code: f"/{code}/app/runs/{number}")
        return HTMLResponse(html, 200 if found else 404, headers=PRIVATE)
    return view


def report_letter(language):
    def view(request):
        user, found = find_report(request, language)
        if not found or not found["letter"]:
            return problem("Not found.", 404)
        return PlainTextResponse(found["letter"], headers={**PRIVATE,
            "Content-Disposition": f'attachment; filename="authhound-{found["id"]}.txt"'})
    return view


def report_language(request):
    language = pages.best_language(request.headers.get("accept-language"))
    return RedirectResponse(f"/{language}/app/runs/{request.path_params['id']}", 302, headers=PRIVATE)


def health(request):
    db.one("SELECT 1 AS ok")
    return answer({"ok": True})


async def crashed(request, error):
    print("CRASH", request.url.path, repr(error), flush=True)
    return problem("Something broke on our side. Please try again.", 500)


routes = [
    Route("/app", workspace), Route("/health", health), *pages.routes,
    Route("/app/runs/{id:int}", report_language),
    *[Route(f"/{code}/app/runs/{{id:int}}", report_page(code)) for code in pages.LANGUAGES],
    *[Route(f"/{code}/app/runs/{{id:int}}/letter", report_letter(code)) for code in pages.LANGUAGES],
    Route("/api/me", me), Route("/api/jobs", my_jobs),
    Route("/api/signup", takes_json(signup), methods=["POST"]),
    Route("/api/login", takes_json(login), methods=["POST"]),
    Route("/api/logout", logout, methods=["POST"]),
    Route("/api/jobs", new_job, methods=["POST"]),
    Route("/api/jobs/{id:int}", see_job), Route("/api/files/{id:int}", download),
    Route("/api/pay", go_pay, methods=["POST"]),
    Route("/api/stripe", stripe_says, methods=["POST"]),
    Route("/api/delete-me", takes_json(delete_me), methods=["POST"]),
]
try:
    from extra import make_routes                          # some projects add more pages
    routes += make_routes(who, takes_json, answer, problem)
except ImportError:
    pass

db.setup()
app = Starlette(routes=routes, exception_handlers={Exception: crashed})
