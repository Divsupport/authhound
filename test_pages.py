"""Tests that every page works in every language. No AI and no database needed."""
import re

import pytest

import pages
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
    assert "{" not in html.split("</style>")[1]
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


@pytest.mark.parametrize("wanted,expected", [
    ("fr-FR,fr;q=0.9,en;q=0.8", "fr"), ("en;q=0.5,de;q=0.9", "de"), ("zh-CN", "zh"), ("pt-BR", "pt"),
    ("ja,ko", "en"), ("", "en"), (None, "en"), ("fr;q=0,es", "es"), ("fr;q=broken", "en")])
def test_best_language(wanted, expected):
    assert pages.best_language(wanted) == expected
