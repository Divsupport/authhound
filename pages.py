"""pages.py - builds the website pages in every language.

The words are in locales/, the shapes are in templates/ and the numbers are in config/product.json.
"""
import json
import os
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from starlette.responses import HTMLResponse, RedirectResponse
from starlette.routing import Route

import settings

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
PAGES = ["legal"]                                      # every page here exists in every language

# autoescape: text can never turn into code. StrictUndefined: a missing word is an error, not a gap.
shapes = Environment(loader=FileSystemLoader(HERE / "templates"), autoescape=True,
                     undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True)


def build(page, language):
    """Make one page in one language."""
    def t(key, **values):
        return WORDS[language][key].format(**values)

    return shapes.get_template(f"{page}.html").render(
        t=t, page=page, language=language, languages=LANGUAGES, names=NAMES, default=DEFAULT,
        tag=lambda code: TAGS.get(code, code), site=SITE,
        direction="rtl" if language in RIGHT_TO_LEFT else "ltr",
        product=settings.PRODUCT, keep=settings.KEEP)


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
        return HTMLResponse(build(page, language), headers={"Content-Language": TAGS.get(language, language)})
    return view


def send_to_language(page):
    """/legal has no language, so send the visitor to /fr/legal, /en/legal..."""
    def view(request):
        language = best_language(request.headers.get("accept-language"))
        return RedirectResponse(f"/{language}/{page}", 302, headers={"Vary": "Accept-Language"})
    return view


routes = [Route(f"/{code}/{page}", show(page, code)) for page in PAGES for code in LANGUAGES]
routes += [Route(f"/{page}", send_to_language(page)) for page in PAGES]
