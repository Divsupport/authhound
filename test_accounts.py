"""Tests for passwords, the sign-in page and the guard at the door. No database needed."""
import asyncio
import hashlib
import json
import re
from html import unescape

import pytest

import accounts
import pages
import safety

GOOD = "purple boat under rain"


def test_password_round_trip():
    kept = accounts.scramble(GOOD)
    assert GOOD not in kept and accounts.fits(GOOD, kept) and not accounts.fits(GOOD + "!", kept)
    assert kept != accounts.scramble(GOOD) and not accounts.is_old(kept)


def test_old_passwords_still_work_and_are_marked_for_upgrade():
    salt = "ab" * 16
    old = f"{salt}:" + hashlib.scrypt(b"short-1!", salt=bytes.fromhex(salt), n=2**14, r=8, p=1).hex()
    assert accounts.fits("short-1!", old) and not accounts.fits("wrong", old) and accounts.is_old(old)


def test_nobody_and_demo_have_no_password():
    assert not accounts.fits("", accounts.NOBODY) and not accounts.fits("none", "none")


@pytest.mark.parametrize("password,code", [
    ("elevenchars", "password"), ("x" * 201, "password"), ("Password2026!", "common"), ("P@ssw0rd1234", "common"),
    ("123456789012", "common"), ("aaaaaaaaaaaa", "common"), ("abcdefghijkl", "common"), ("qwertyuiop12", "common"),
    ("marie.dupont1", "common"), (GOOD, None), ("my password is a blue whale", None), ("我喜欢在雨天慢慢地喝热茶", None)])
def test_password_rules(password, code):
    assert accounts.password_problem(password, "marie.dupont@example.com") == code


@pytest.mark.parametrize("wanted,goes", [
    ("/app", "/app"), ("/fr/app/runs/7", "/fr/app/runs/7"), ("/fr/app/runs", "/fr/app/runs"), ("/de/app/account", "/de/app/account"), ("/de/app/account?upgrade", "/de/app/account?upgrade"), ("/de/app/account?x=//bad.example", "/app"), ("/app/runs/../x", "/app"),
    ("https://bad.example", "/app"), ("//bad.example", "/app"),
    ("/app\n", "/app"), ("/api/logout", "/app"), ("javascript:alert(1)", "/app"), (None, "/app")])
def test_after_sign_in_you_stay_on_our_site(wanted, goes):
    assert accounts.next_page(wanted) == goes


@pytest.mark.parametrize("code", pages.LANGUAGES)
def test_sign_in_page_in_every_language(code):
    html = pages.sign_in(code, "register", "/app/runs/7")
    errors = json.loads(unescape(re.search('data-errors="([^"]*)"', html)[1]))
    assert len(errors) == 9 and "{minutes}" in errors["rate"]
    assert 'data-next="/app/runs/7"' in html and "[1]" not in html and "&lt;a" not in html
    assert html.count(f'href="/{code}/legal#') >= 4
    assert not re.search("[\U0001F000-\U0001FAFF\u2600-\u27BF]", html)


@pytest.mark.parametrize("headers,elsewhere", [
    ({}, False), ({"origin": "http://localhost:8002"}, False), ({"origin": "https://bad.example"}, True),
    ({"origin": "null"}, True), ({"origin": "http://localhost:9999"}, True),
    ({"sec-fetch-site": "cross-site"}, True), ({"sec-fetch-site": "same-origin"}, False)])
def test_other_websites_are_noticed(headers, elsewhere):
    assert safety.from_elsewhere({"host": "localhost:8002", **headers}) == elsewhere


def visit(method, headers):
    sent = []

    async def inside(scope, receive, send):
        await send({"type": "http.response.start", "status": 200, "headers": []})

    async def send(message):
        sent.append(message)

    scope = {"type": "http", "method": method, "headers": [(k.encode(), v.encode()) for k, v in headers.items()]}
    asyncio.run(safety.Guard(inside, https=True)(scope, None, send))
    return sent[0]["status"], {k.decode(): v.decode() for k, v in sent[0]["headers"]}


def test_guard_blocks_changes_from_other_websites():
    bad = {"host": "localhost:8002", "origin": "https://bad.example"}
    assert visit("POST", bad)[0] == 403 and visit("GET", bad)[0] == 200
    status, rules = visit("POST", {"host": "localhost:8002", "origin": "http://localhost:8002"})
    assert status == 200 and rules["x-content-type-options"] == "nosniff" and "strict-transport-security" in rules


def test_only_our_own_scripts_may_run():
    rules = safety.page_rules("<script>mine()</script>")
    script = rules.split("script-src ")[1].split(";")[0]
    assert script.startswith("'sha256-") and "unsafe" not in script
