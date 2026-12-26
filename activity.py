"""activity.py - the log of important actions: who, what, when and how it ended.

It never contains notes, quotes, passwords, emails or cookies.
"""
import secrets

import settings

DAYS = settings.KEEP["audit_event_days"]
ACTIONS = ["sign_in", "sign_in_failed", "sign_up", "demo_open", "password_change", "sign_out", "case_submit",
           "report_open", "letter_export", "data_export", "plan_change", "account_delete"]
ADD = "INSERT INTO events (actor, action, target, request_id) VALUES (%s, %s, %s, %s)"
LATEST = "SELECT at, action, target FROM events WHERE actor = %s ORDER BY id DESC LIMIT %s"
# after an account is gone, its lines stay but nobody can see whose they were
FORGET = "UPDATE events SET actor = %s WHERE actor = %s"
FORGET_DEMOS = """UPDATE events SET actor = 'deleted-' || md5(random()::text)
    WHERE actor IN (SELECT id::text FROM users WHERE is_demo AND expires_at < now())"""


def entry(request, user_id, action, target=""):
    """The values for ADD. An unknown action is a programming mistake, so stop loudly."""
    if action not in ACTIONS:
        raise ValueError(action)
    return str(user_id), action, str(target), getattr(request.state, "request_id", "")


def nobody():
    return "deleted-" + secrets.token_hex(8)
