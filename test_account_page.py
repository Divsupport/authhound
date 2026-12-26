"""Tests for limits, the activity log and the account page. No AI and no database needed."""
import re
from datetime import date, datetime, timezone
from types import SimpleNamespace

import pytest

import activity
import limits
import pages
import settings

QUOTA = {"day": 3, "day_left": 1, "month": 30, "month_left": 0}
EVENTS = [{"action": action, "target": "7", "iso": datetime(2026, 12, 26, tzinfo=timezone.utc).isoformat(), "day": "x"}
          for action in activity.ACTIONS if action != "account_delete"]


def show(code, plan="free", demo=False, **more):
    user = {"email": "a@example.com", "plan": plan, "is_demo": demo}
    return pages.account(code, user, QUOTA, EVENTS, **{"can_pay": False, "paid": False, **more})


@pytest.mark.parametrize("plan,name", [("free", "sandbox"), ("pro", "professional")])
def test_limits_come_from_the_shared_settings(plan, name):
    rules = settings.PLANS[name]
    fresh = limits.quota(plan, {"today": 0, "month": 0}, extra=0)
    assert (fresh["day_left"], fresh["month_left"]) == (rules["checks_per_day"], rules["checks_per_month"])
    full = limits.quota(plan, {"today": 1, "month": rules["checks_per_month"] + 5}, extra=0)
    assert full["month_left"] == 0 and full["day_left"] == rules["checks_per_day"] - 1


@pytest.mark.parametrize("today,first", [(date(2026, 12, 31), date(2027, 1, 1)), (date(2026, 11, 1), date(2026, 12, 1)), (date(2027, 1, 31), date(2027, 2, 1))])
def test_first_day_of_next_month(today, first):
    assert limits.next_month(today) == first


def test_activity_log_takes_only_known_actions():
    request = SimpleNamespace(state=SimpleNamespace(request_id="abc"))
    assert activity.entry(request, 5, "case_submit", 7) == ("5", "case_submit", "7", "abc")
    with pytest.raises(ValueError):
        activity.entry(request, 5, "wrote " + "a secret note")
    assert activity.nobody() != activity.nobody()


@pytest.mark.parametrize("code", pages.LANGUAGES)
def test_account_page_in_every_language(code):
    html, t = show(code), pages.tools(code)["t"]
    for event in EVENTS:
        assert t("event." + event["action"]) in html.replace("&#39;", "'")
    assert 'id="password"' in html and 'id="billing"' not in html and f'href="/{code}/app/account"' in html
    assert not re.search("[\U0001F000-\U0001FAFF\u2600-\u27BF]", html)
    assert t("legal.privacy.activity", days=settings.KEEP["audit_event_days"]) in pages.build("legal", code).replace("&#39;", "'")


def test_a_demo_has_no_password_to_change_or_confirm():
    html = show("en", demo=True)
    assert 'id="password"' not in html and 'id="sure"' not in html and "Demo workspace" in html


def test_payment_button_and_message():
    html = show("en", plan="pro", can_pay=True, paid=True)
    assert "Manage billing" in html and "Payment received" in html
