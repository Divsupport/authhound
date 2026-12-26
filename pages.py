"""pages.py - builds the website pages in every language.

The words are in locales/, the shapes are in templates/ and the numbers are in config/product.json.
"""
import json
import os
import re
from datetime import date
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlencode

from babel.dates import format_date
from babel.numbers import format_currency, format_decimal
from jinja2 import Environment, FileSystemLoader, StrictUndefined
from starlette.responses import HTMLResponse, RedirectResponse
from starlette.routing import Route

import accounts
import samples
import settings
from safety import page_rules

HERE = Path(__file__).parent
SITE = (os.getenv("SITE_URL") or "http://localhost:8000").rstrip("/")
LANGUAGES = settings.PRODUCT["product"]["locales"]
DEFAULT = settings.PRODUCT["product"]["default_locale"]
RIGHT_TO_LEFT = settings.PRODUCT["product"]["rtl_locales"]
NAMES = {"en": "English", "fr": "Français", "es": "Español", "de": "Deutsch",
         "pt": "Português", "it": "Italiano", "zh": "简体中文", "ar": "العربية"}
TAGS = {"pt": "pt-BR", "zh": "zh-Hans"}              # the exact names that browsers use
WORDS = {code: json.loads((HERE / "locales" / f"{code}.json").read_text(encoding="utf-8"))
         for code in LANGUAGES}
# the Contact page appears when config/product.json has an email address
EMAIL = settings.PRODUCT["support"]["contact_email"]
PAGES = ["home", "security", "about", "legal"] + (["contact"] if EMAIL else [])

# autoescape: text can never turn into code. StrictUndefined: a missing word is an error, not a gap.
shapes = Environment(loader=FileSystemLoader(HERE / "templates"), autoescape=True,
                     undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True)


def address(page, language):
    """/fr is the French home page and /fr/legal is the French legal page."""
    return f"/{language}" if page == "home" else f"/{language}/{page}"


@lru_cache(maxsize=None)
def tools(language):
    """The helpers that write words, dates, numbers and prices in one language."""
    region = TAGS.get(language, language).replace("-", "_")      # how Babel writes pt-BR

    def t(key, **values):
        return WORDS[language][key].format(**values)

    def day(iso):
        return format_date(date.fromisoformat(iso), "medium", locale=region)

    def number(value):
        return format_decimal(value, locale=region)

    def money(cents):
        text = format_currency(cents / 100, settings.PRODUCT["billing"]["currency"], locale=region)
        return text if cents % 100 else text.replace(".00", "").replace(",00", "")

    return {"t": t, "day": day, "number": number, "money": money}


def draw(page, language, place=None, user=None, **more):
    """Make one page in one language. place(code) is the address of this page in another language."""
    return shapes.get_template(f"{page}.html").render(
        **tools(language), **more, user=user, place=place or (lambda code: address(page, code)),
        page=page, language=language, languages=LANGUAGES, names=NAMES, default=DEFAULT,
        tag=lambda code: TAGS.get(code, code), site=SITE,
        direction="rtl" if language in RIGHT_TO_LEFT else "ltr",
        url=lambda name, code=language: address(name, code), pages=PAGES,
        plans=settings.PLANS, evidence=settings.PRODUCT["evidence"],
        product=settings.PRODUCT, keep=settings.KEEP, email=EMAIL, workspace=f"/{language}/app",
        idle_hours=accounts.IDLE_HOURS, demo_hours=accounts.DEMO_HOURS)


def reply(html, status=200, headers=None):
    """Send a page together with its safety rules."""
    return HTMLResponse(html, status, headers={**(headers or {}), "Content-Security-Policy": page_rules(html)})


def public(page, language, user=None):
    more = {}
    if page == "home":
        words = tools(language)
        more = {"samples": samples.prepare(words["t"], words["day"])}
    return draw(page, language, user=user, **more)


@lru_cache(maxsize=None)                               # make each page for strangers once, then remember it
def build(page, language):
    return public(page, language)


def member(request):
    """Who is looking? web.py puts the real answer here. None = a stranger."""


def sign_in(language, tab="sign-in", wanted="/app"):
    """The page with two tabs: sign in and create account."""
    words = WORDS[language]
    errors = {code: words["auth.error." + code] for code in
              ("credentials", "email", "password", "common", "terms", "rate", "exists", "broken")}
    return draw("auth", language, tab=tab, next=wanted, errors={**errors, "offline": words["common.offline"]},
                place=lambda code: f"/{code}/auth?" + urlencode(
                    {"tab": tab, "next": re.sub("^/[a-z]{2}/", f"/{code}/", wanted)}))


# the code of a problem -> the words for it
PROBLEMS = {**{code: "intake.error." + code for code in (
    "reference", "date", "note", "future", "identifier", "limit", "length", "synthetic", "line")},
    "empty": "intake.empty", "quota": "app.quota.reached.body", "capacity": "common.capacity",
    "session": "common.session_expired", "offline": "common.offline", "broken": "auth.error.broken",
    "month": "app.quota.month_reached.body"}
ACCOUNT_PROBLEMS = {"password": "auth.error.password", "common": "auth.error.common", "rate": "auth.error.rate",
                    "wrong": "account.password.wrong", "billing": "account.billing.error",
                    "session": "common.session_expired", "offline": "common.offline", "broken": "auth.error.broken"}


def account(language, user, quota, events, can_pay, paid):
    """Plan, password, activity, export and deletion."""
    return draw("account", language, user=user, quota=quota, events=events, can_pay=can_pay, paid=paid,
                errors={code: WORDS[language][key] for code, key in ACCOUNT_PROBLEMS.items()},
                place=lambda code: f"/{code}/app/account")


def new_case(language, user, quota):
    """The page where a member writes a new case."""
    cases = [{"key": case["key"], "notes": case["notes"]} for case in samples.CASES]
    return draw("workspace", language, user=user, quota=quota, samples=cases, today=samples.ASKED,
                errors={code: WORDS[language][key] for code, key in PROBLEMS.items()},
                place=lambda code: f"/{code}/app")


def best_language(wanted):
    """Read what the browser asks for, like "fr-FR,fr;q=0.9,en;q=0.8", and pick our best match."""
    choices = []
    for part in (wanted or "")[:500].split(","):
        name, _, rest = part.strip().partition(";")
        code = name.strip().lower().split("-")[0]
        try:
            score = float(rest.strip().removeprefix("q=")) if rest else 1.0
        except ValueError:
            score = 0.0
        if code in LANGUAGES and score > 0:
            choices.append((score, code))
    return max(choices, key=lambda choice: choice[0])[1] if choices else DEFAULT


def show(page, language):
    def view(request):
        headers = {"Content-Language": TAGS.get(language, language), "Vary": "Cookie"}
        user = member(request)
        if user:                                       # a member sees their own plan: never store that page
            return reply(public(page, language, user), headers={**headers, "Cache-Control": "no-store"})
        return reply(build(page, language), headers=headers)
    return view


def send_to_language(page):
    """/ and /legal have no language, so send the visitor to /fr, /fr/legal..."""
    def view(request):
        language = best_language(request.headers.get("accept-language"))
        return RedirectResponse(address(page, language), 302, headers={"Vary": "Accept-Language"})
    return view


routes = [Route(address(page, code), show(page, code)) for page in PAGES for code in LANGUAGES]
routes += [Route("/" if page == "home" else f"/{page}", send_to_language(page)) for page in PAGES]
