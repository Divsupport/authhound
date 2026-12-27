"""web.py - the front desk. It greets people and writes down jobs. It never does slow work."""
import hashlib
import hmac
import json
import os
import secrets
from datetime import datetime, timezone
from urllib.parse import quote, urlencode

from anyio import CapacityLimiter, to_thread
from psycopg.types.json import Jsonb
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.concurrency import run_in_threadpool
from starlette.responses import JSONResponse, PlainTextResponse, RedirectResponse, Response
from starlette.routing import Route

import accounts
import activity
import db
import history
import intake
import job
import limits
import pages
import pay
import report
import settings
from safety import Guard

# prices and limits come from config/product.json
SESSION_DAYS = settings.KEEP["session_days"]
EVERYBODY = int(os.getenv("ALL_PER_DAY") or 500)      # all members together: guards your bill
MAX_LETTERS = 400_000                                 # the longest message we read
SAFE_COOKIE = pay.SITE.startswith("https")
SCRAMBLERS = CapacityLimiter(2)                       # each one needs 128 MB: two at a time
PRIVATE = {"Cache-Control": "no-store", "X-Robots-Tag": "noindex"}   # pages about one member


def answer(data, status=200):
    return JSONResponse(data, status)


def problem(text, status=400):
    return JSONResponse({"error": text}, status)


# ---------- the "who are you" cookie ----------

def short(token):
    return hashlib.sha256(token.encode()).hexdigest()


def who(request):
    """Look at the cookie and find the member. None = a stranger."""
    token = request.cookies.get("session", "")
    user = db.one("""SELECT u.*, s.seen < now() - interval '5 minutes' AS quiet
                     FROM users u JOIN sessions s ON s.user_id = u.id
                     WHERE s.token = %s AND s.ends > now() AND s.seen > now() - make_interval(hours => %s)
                     AND (u.expires_at IS NULL OR u.expires_at > now())""",
                  short(token), accounts.IDLE_HOURS) if token else None
    if user and user["quiet"]:                        # remember: still here
        db.do("UPDATE sessions SET seen = now() WHERE token = %s", short(token))
    return user


pages.member = who                                     # the public pages want to know it too


def let_in(user_id, hours=SESSION_DAYS * 24):
    token = secrets.token_urlsafe(32)
    db.do("INSERT INTO sessions (token, user_id, ends) VALUES (%s, %s, now() + make_interval(hours => %s))",
          short(token), user_id, hours)
    reply = answer({"ok": True})
    reply.set_cookie("session", token, max_age=hours * 3600, httponly=True,
                     secure=SAFE_COOKIE, samesite="lax")
    return reply


def too_often(key, limit, minutes):
    """Stops robots that try again and again. Emails and addresses are stored scrambled."""
    key = hmac.new(os.environ["DATABASE_URL"].encode(), key.encode(), "sha256").hexdigest()
    db.do("INSERT INTO hits (who) VALUES (%s)", key)
    row = db.one("SELECT count(*) AS n FROM hits WHERE who = %s "
                 "AND at > now() - make_interval(mins => %s)", key, minutes)
    return row["n"] > limit


def refuse(code, status=400, **numbers):
    """A problem with a code. The page shows it in the reader's language."""
    text = pages.WORDS["en"][pages.ACCOUNT_PROBLEMS.get(code, "auth.error." + code)].format(**numbers)
    return JSONResponse({"error": text, "code": code, "numbers": numbers}, status)


def remember(request, user_id, action, target=""):
    """Write one line in the activity log."""
    db.do(activity.ADD, *activity.entry(request, user_id, action, target))


def takes_json(work, lanes=None):
    """Read the message first, then do the work in a side thread so nobody waits."""
    async def handler(request):
        body = b""
        async for piece in request.stream():
            body += piece
            if len(body) > MAX_LETTERS:
                return problem("This message is too big.", 413)
        try:
            data = None if b"\\u0000" in body else json.loads(body)      # the database cannot keep this one
        except (ValueError, RecursionError):
            data = None
        if not isinstance(data, dict):
            return problem("I could not read that message.")
        return await to_thread.run_sync(work, request, data, limiter=lanes)
    return handler


def signup(request, data):
    email = str(data.get("email") or "").strip().lower()
    password = str(data.get("password") or "")
    if not accounts.real_email(email):
        return refuse("email")
    wrong = accounts.password_problem(password, email)
    if wrong:
        return refuse(wrong, min=accounts.SHORTEST)
    if data.get("terms") is not True:
        return refuse("terms")
    if too_often("signup " + request.client.host, int(os.getenv("SIGNUPS_PER_HOUR") or 10), 60):
        return refuse("rate", 429, minutes=60)
    row = db.one("INSERT INTO users (email, password, terms_version, terms_accepted_at) "
                 "VALUES (%s, %s, %s, now()) ON CONFLICT DO NOTHING RETURNING id",
                 email, accounts.scramble(password), accounts.TERMS)
    if not row:
        return refuse("exists", 409)
    remember(request, row["id"], "sign_up")
    return let_in(row["id"])


def login(request, data):
    email = str(data.get("email") or "").strip().lower()[:200]
    password = str(data.get("password") or "")[:accounts.LONGEST]
    if too_often("login " + email, 10, 15) or too_often("login " + request.client.host, 50, 15):
        return refuse("rate", 429, minutes=15)
    user = db.one("SELECT * FROM users WHERE email = %s", email)
    if not accounts.fits(password, user["password"] if user else accounts.NOBODY):
        if user:                                      # an unknown email is not written down
            remember(request, user["id"], "sign_in_failed")
        return refuse("credentials", 401)
    if accounts.is_old(user["password"]):             # an older account: scramble it the stronger way
        db.do("UPDATE users SET password = %s WHERE id = %s AND password = %s",
              accounts.scramble(password), user["id"], user["password"])
    remember(request, user["id"], "sign_in")
    return let_in(user["id"])


def demo(request, data):
    """A workspace without an account. The worker deletes it after one day."""
    if too_often("demo " + request.client.host, int(os.getenv("DEMOS_PER_HOUR") or 10), 60):
        return refuse("rate", 429, minutes=60)
    row = db.one("INSERT INTO users (email, password, is_demo, expires_at) "
                 "VALUES (%s, 'none', true, now() + make_interval(hours => %s)) RETURNING id",
                 f"demo-{secrets.token_hex(8)}@demo.invalid", accounts.DEMO_HOURS)
    remember(request, row["id"], "demo_open")
    return let_in(row["id"], accounts.DEMO_HOURS)


def new_password(request, data):
    user = who(request)
    if not user or user["is_demo"]:
        return refuse("session", 401)
    if too_often(f'password {user["id"]}', 10, 15):
        return refuse("rate", 429, minutes=15)
    if not accounts.fits(str(data.get("password") or "")[:accounts.LONGEST], user["password"]):
        return refuse("wrong", 401)
    fresh = str(data.get("new") or "")
    wrong = accounts.password_problem(fresh, user["email"])
    if wrong:
        return refuse(wrong, min=accounts.SHORTEST)
    db.do("UPDATE users SET password = %s WHERE id = %s", accounts.scramble(fresh), user["id"])
    db.do("DELETE FROM sessions WHERE user_id = %s", user["id"])       # sign out every device
    remember(request, user["id"], "password_change")
    return let_in(user["id"])                                          # and sign this one in again


def logout(request):
    user = who(request)
    if user:
        remember(request, user["id"], "sign_out")
    db.do("DELETE FROM sessions WHERE token = %s", short(request.cookies.get("session", "")))
    reply = answer({"ok": True})
    reply.delete_cookie("session")
    return reply


# ---------- jobs ----------

def quota_of(line, user):
    return limits.quota(user["plan"], line.execute(limits.USED, (user["id"],)).fetchone())


def checks_by_everybody(line):
    return line.execute("SELECT count(*) AS n FROM jobs WHERE created >= date_trunc('day', now())").fetchone()["n"]


def new_case(request, data):
    user = who(request)
    if not user:
        return refuse_case("session", 401)
    try:
        inputs = intake.clean_case(data)
    except job.UserMistake as mistake:                # nothing is saved, not even the text
        return refuse_case(mistake.code, **mistake.numbers)
    key = str(data.get("key") or secrets.token_hex(16))[:64]
    with db.pool.connection() as line:
        # lock this member's row: two clicks at the same time cannot cheat the limit
        line.execute("SELECT 1 FROM users WHERE id = %s FOR UPDATE", (user["id"],))
        same = line.execute("SELECT id FROM jobs WHERE user_id = %s AND key = %s", (user["id"], key)).fetchone()
        if same:                                      # the same click arrived twice: one case, one check
            return answer({"id": same["id"]})
        quota = quota_of(line, user)
        if not quota["month_left"]:
            again = limits.next_month(datetime.now(timezone.utc).date())
            return refuse_case("month", 429, limit=quota["month"], date=again.isoformat())
        if not quota["day_left"]:
            return refuse_case("quota", 429, limit=quota["day"], time="00:00 UTC")
        if checks_by_everybody(line) >= EVERYBODY:
            return refuse_case("capacity", 503)
        new = line.execute("INSERT INTO jobs (user_id, action, inputs, urgent, key) "
                           "VALUES (%s, 'check', %s, %s, %s) RETURNING id",
                           (user["id"], Jsonb(inputs), user["plan"] == "pro", key)).fetchone()["id"]
        line.execute(activity.ADD, activity.entry(request, user["id"], "case_submit", new))
    return answer({"id": new})


def refuse_case(code, status=400, **numbers):
    text = pages.WORDS["en"][pages.PROBLEMS[code]].format(**numbers)
    return JSONResponse({"error": text, "code": code, "numbers": numbers}, status)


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
    if not pay.READY or user["is_demo"]:
        return refuse("billing")
    return answer({"url": pay.manage_page(user) if user["plan"] == "pro" else pay.pay_page(user)})


async def stripe_says(request):
    body = await request.body()
    if not pay.READY or not pay.really_from_stripe(body, request.headers.get(
            "stripe-signature", "")):
        return problem("Not from Stripe.")
    thing = (await request.json())["data"]["object"]
    if thing.get("customer"):
        await run_in_threadpool(new_plan, request, thing["customer"])
    return answer({"ok": True})


def new_plan(request, customer):
    find = "SELECT id, plan FROM users WHERE stripe_customer = %s"
    before = db.one(find, customer)
    pay.refresh_plan(customer)
    after = db.one(find, customer)
    if before and after and before["plan"] != after["plan"]:
        remember(request, after["id"], "plan_change", after["plan"])


def export(request):
    """Everything we keep about this member, in one file. No password and no cookies."""
    user = who(request)
    if not user:
        return refuse("session", 401)
    if too_often(f'export {user["id"]}', 10, 60):
        return refuse("rate", 429, minutes=60)
    remember(request, user["id"], "data_export")
    cases = db.many("SELECT id, status, inputs, result, error, created, finished FROM jobs WHERE user_id = %s "
                    "ORDER BY id", user["id"])
    events = db.many("SELECT at, action, target FROM events WHERE actor = %s ORDER BY id", str(user["id"]))
    data = {"exported": datetime.now(timezone.utc),
            "account": {name: user[name] for name in ("email", "plan", "created", "terms_version",
                                                      "terms_accepted_at", "is_demo", "expires_at")},
            "cases": cases, "activity": events}
    text = json.dumps(data, ensure_ascii=False, indent=2, default=lambda moment: moment.isoformat())
    return Response(text, media_type="application/json", headers={
        **PRIVATE, "Content-Disposition": 'attachment; filename="authhound-export.json"'})


def delete_me(request, data):
    user = who(request)
    if not user:
        return refuse("session", 401)
    if not user["is_demo"]:
        if too_often(f'password {user["id"]}', 10, 15):
            return refuse("rate", 429, minutes=15)
        if not accounts.fits(str(data.get("password") or "")[:accounts.LONGEST], user["password"]):
            return refuse("wrong", 401)
    pay.stop_paying(user)                                  # first stop the payments
    remember(request, user["id"], "account_delete")
    with db.pool.connection() as line:                     # both, or nothing
        line.execute(activity.FORGET, (activity.nobody(), str(user["id"])))
        line.execute("DELETE FROM users WHERE id = %s", (user["id"],))      # cases, files and sessions go too
    return answer({"ok": True})


# ---------- pages ----------

def workspace(request):
    """/app has no language: pick one and go there."""
    language = pages.best_language(request.headers.get("accept-language"))
    more = "?new" if "new" in request.query_params else ""
    return RedirectResponse(f"/{language}/app{more}", 302, headers=PRIVATE)


def case_page(language):
    def view(request):
        user = who(request)
        if not user:
            new = "new" in request.query_params
            return to_the_door(request, language, tab="register" if new else "sign-in", next=f"/{language}/app")
        with db.pool.connection() as line:
            quota = quota_of(line, user)
        return pages.reply(pages.new_case(language, user, quota), headers=PRIVATE)
    return view


def account_page(language):
    def view(request):
        user = who(request)
        if not user:
            if "upgrade" in request.query_params:         # new here? make an account first, then pay
                return to_the_door(request, language, tab="register", next=request.url.path + "?upgrade")
            return to_the_door(request, language, next=request.url.path)
        with db.pool.connection() as line:
            quota = quota_of(line, user)
        day = pages.tools(language)["day"]
        events = [{**e, "iso": e["at"].isoformat(), "day": day(e["at"].date().isoformat())}
                  for e in db.many(activity.LATEST, str(user["id"]), 8)]
        html = pages.account(language, user, quota, events, pay.READY and not user["is_demo"],
                             "paid" in request.query_params)
        return pages.reply(html, headers=PRIVATE)
    return view


def account_language(request):
    language = pages.best_language(request.headers.get("accept-language"))
    more = "?paid=yes" if "paid" in request.query_params else ""
    return RedirectResponse(f"/{language}/app/account{more}", 302, headers=PRIVATE)


def to_the_door(request, language=None, **more):
    language = language or pages.best_language(request.headers.get("accept-language"))
    return RedirectResponse(f"/{language}/auth?" + urlencode(more), 302, headers=PRIVATE)


def sign_in_page(language):
    def view(request):
        wanted = accounts.next_page(request.query_params.get("next"))
        wanted = f"/{language}/app" if wanted == "/app" else wanted
        tab = "register" if request.query_params.get("tab") == "register" else "sign-in"
        user = who(request)
        if user and not (user["is_demo"] and tab == "register"):      # a demo may still make a real account
            return RedirectResponse(wanted, 302, headers=PRIVATE)
        return pages.reply(pages.sign_in(language, tab, wanted), headers=PRIVATE)
    return view


def find_report(request, language):
    """Only the owner can open a report. Everybody else gets "not found"."""
    user = who(request)
    row = user and db.one("""SELECT id, status, inputs, result, error, created,
        (SELECT count(*) FROM jobs b WHERE b.status = 'waiting' AND b.id < a.id) AS before
        FROM jobs a WHERE id = %s AND user_id = %s""", request.path_params["id"], user["id"])
    tools = pages.tools(language)
    return user, row and report.prepare(row, tools["t"], tools["day"])


def history_page(language):
    """Every case of this member. The filters live in the address, so Refresh and Back keep them."""
    def view(request):
        user = who(request)
        if not user:
            return to_the_door(request, language, next=request.url.path)
        wish = history.wishes(request.query_params)
        rows = db.many(history.FIND, *history.question(user["id"], wish))
        if not rows and wish["page"] > 1:                     # past the last page: go to the first
            return RedirectResponse(address_of(language, {**wish, "page": 1}), 302, headers=PRIVATE)
        tools = pages.tools(language)
        html = pages.draw("runs", language, user=user, rows=history.prepare(rows, tools["day"]), wish=wish,
                          states=history.STATES, last=history.page_count(rows[0]["total"] if rows else 0),
                          turn=lambda number: address_of(language, {**wish, "page": number}),
                          place=lambda code: address_of(code, wish))
        return pages.reply(html, headers=PRIVATE)
    return view


def address_of(language, wish):
    kept = {name: value for name, value in wish.items() if value and (name, value) != ("page", 1)}
    return f"/{language}/app/runs" + ("?" + urlencode(kept) if kept else "")


def history_language(request):
    language = pages.best_language(request.headers.get("accept-language"))
    return RedirectResponse(f"/{language}/app/runs", 302, headers=PRIVATE)


def report_page(language):
    def view(request):
        user, found = find_report(request, language)
        if not user:
            return to_the_door(request, language, next=request.url.path)
        number = request.path_params["id"]
        if found and found["state"] not in ("queued", "running"):
            remember(request, user["id"], "report_open", number)
        html = pages.draw("report" if found else "not_found", language, user=user, report=found,
                          place=lambda code: f"/{code}/app/runs/{number}")
        return pages.reply(html, 200 if found else 404, headers=PRIVATE)
    return view


def report_letter(language):
    def view(request):
        user, found = find_report(request, language)
        if not found or not found["letter"]:
            return problem("Not found.", 404)
        remember(request, user["id"], "letter_export", found["id"])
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
    print("CRASH", getattr(request.state, "request_id", ""), request.url.path, repr(error), flush=True)
    return problem("Something broke on our side. Please try again.", 500)


routes = [
    Route("/app", workspace), Route("/app/account", account_language), Route("/health", health), *pages.routes,
    *[Route(f"/{code}/app", case_page(code)) for code in pages.LANGUAGES],
    *[Route(f"/{code}/app/account", account_page(code)) for code in pages.LANGUAGES],
    Route("/auth", to_the_door), *[Route(f"/{code}/auth", sign_in_page(code)) for code in pages.LANGUAGES],
    Route("/app/runs", history_language), Route("/app/runs/{id:int}", report_language),
    *[Route(f"/{code}/app/runs", history_page(code)) for code in pages.LANGUAGES],
    *[Route(f"/{code}/app/runs/{{id:int}}", report_page(code)) for code in pages.LANGUAGES],
    *[Route(f"/{code}/app/runs/{{id:int}}/letter", report_letter(code)) for code in pages.LANGUAGES],
    Route("/api/export", export),
    Route("/api/signup", takes_json(signup, SCRAMBLERS), methods=["POST"]),
    Route("/api/login", takes_json(login, SCRAMBLERS), methods=["POST"]),
    Route("/api/demo", takes_json(demo), methods=["POST"]),
    Route("/api/password", takes_json(new_password, SCRAMBLERS), methods=["POST"]),
    Route("/api/logout", logout, methods=["POST"]),
    Route("/api/cases", takes_json(new_case), methods=["POST"]),
    Route("/api/jobs/{id:int}", see_job), Route("/api/files/{id:int}", download),
    Route("/api/pay", go_pay, methods=["POST"]),
    Route("/api/stripe", stripe_says, methods=["POST"]),
    Route("/api/delete-me", takes_json(delete_me, SCRAMBLERS), methods=["POST"]),
]
try:
    from extra import make_routes                          # some projects add more pages
    routes += make_routes(who, takes_json, answer, problem)
except ImportError:
    pass

db.setup()
app = Starlette(routes=routes, exception_handlers={Exception: crashed},
                middleware=[Middleware(Guard, https=SAFE_COOKIE)])
