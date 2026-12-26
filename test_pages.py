"""Tests that every page works in every language. No AI and no database needed."""
import re

import pytest

import pages
import samples
import settings

EVERY_PAGE = [(page, code) for page in pages.PAGES for code in pages.LANGUAGES]


def places(text):
    """The names in curly brackets, like {days}"""
    return sorted(re.findall(r"\{(\w+)\}", text))


@pytest.mark.parametrize("code", pages.LANGUAGES)
def test_no_word_is_missing(code):
    english, other = pages.WORDS["en"], pages.WORDS[code]
    assert english.keys() == other.keys()
    assert all(other[key].strip() for key in other)
    assert [key for key in english if places(english[key]) != places(other[key])] == []


@pytest.mark.parametrize("page,code", EVERY_PAGE)
def test_page_is_complete(page, code):
    html = pages.build(page, code)
    assert "{" not in html.split("</style>")[1].split("<script>")[0]
    assert f'dir="{"rtl" if code == "ar" else "ltr"}"' in html.split("<head>")[0]
    assert html.count('aria-current="page"') == 1
    assert not re.search("[\U0001F000-\U0001FAFF\u2600-\u27BF]", html)      # no emojis


@pytest.mark.parametrize("code", pages.LANGUAGES)
def test_legal_page_shows_the_shared_numbers(code):
    html = pages.build("legal", code)
    line = pages.WORDS[code]["legal.privacy.retention"].format(
        case_days=settings.KEEP["case_days"], backup_days=settings.KEEP["backup_days"],
        session_days=settings.KEEP["session_days"], rate_days=settings.KEEP["rate_limit_log_days"])
    assert line in html


@pytest.mark.parametrize("page,code", EVERY_PAGE)
def test_every_link_goes_somewhere(page, code):
    known = {pages.address(p, c) for p in pages.PAGES for c in pages.LANGUAGES} | {f"/{c}/app" for c in pages.LANGUAGES} | {""}
    for link in re.findall(r'<a [^>]*href="([^"]*)"', pages.build(page, code)):
        path, _, place = link.replace("/app?new", "/app").replace("/app/account?upgrade", "/app").partition("#")
        if path.startswith(("https://", "mailto:")):
            continue
        assert path in known, link
        _, language, name = (path + "//").split("/")[:3]
        target = pages.build(page, code) if path == "" or name == "app" else pages.build(name or "home", language)
        assert not place or f'id="{place}"' in target, link


@pytest.mark.parametrize("code", pages.LANGUAGES)
def test_contact_page_appears_with_an_email(code, monkeypatch):
    without = [name for name in pages.PAGES if name != "contact"]
    try:
        for email, names in ((None, without), ("hello@example.com", without + ["contact"])):
            monkeypatch.setattr(pages, "EMAIL", email)
            monkeypatch.setattr(pages, "PAGES", names)
            pages.build.cache_clear()
            assert (f'href="/{code}/contact"' in pages.build("home", code)) == bool(email)
        assert pages.build("contact", code).count('href="mailto:hello@example.com?subject=AuthHound') == 3
    finally:
        pages.build.cache_clear()


def test_contact_email_is_empty_or_real():
    assert pages.EMAIL is None or re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", pages.EMAIL)


def test_sample_cases_say_what_their_names_promise():
    cases = {case["key"]: case for case in samples.prepare(lambda key, **values: key, str)}
    missing = {key: [rule["id"] for rule in case["rules"] if rule["status"] == "missing"]
               for key, case in cases.items()}
    assert missing == {"complete": [], "missing": ["R5"], "duration": ["R2"]}


@pytest.mark.parametrize("code", pages.LANGUAGES)
def test_home_page_shows_the_shared_price(code):
    price = settings.PLANS["professional"]["price_cents"] // 100
    assert re.search(rf'class="price">[^<]*{price}', pages.build("home", code))


@pytest.mark.parametrize("wanted,expected", [
    ("fr-FR,fr;q=0.9,en;q=0.8", "fr"), ("en;q=0.5,de;q=0.9", "de"), ("zh-CN", "zh"), ("pt-BR", "pt"),
    ("ja,ko", "en"), ("", "en"), (None, "en"), ("fr;q=0,es", "es"), ("fr;q=broken", "en")])
def test_best_language(wanted, expected):
    assert pages.best_language(wanted) == expected
