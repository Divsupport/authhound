"""limits.py - how many checks a member may do today and this month. The numbers come from product.json."""
from datetime import date

import settings

EXTRA = settings.extra_checks()                       # more checks a day, only on your own computer
# one question for both counts. A broken check does not count.
USED = """SELECT count(*) FILTER (WHERE created >= date_trunc('day', now())) AS today, count(*) AS month
          FROM jobs WHERE user_id = %s AND status <> 'failed' AND created >= date_trunc('month', now())"""


def quota(plan, used, extra=EXTRA):
    """plan is "free" or "pro". used is {"today": 2, "month": 14}."""
    rules = settings.PLANS["professional" if plan == "pro" else "sandbox"]
    day, month = rules["checks_per_day"] + extra, rules["checks_per_month"] + 30 * extra
    return {"day": day, "month": month, "day_left": max(0, day - used["today"]),
            "month_left": max(0, month - used["month"])}


def next_month(today):
    return date(today.year + today.month // 12, today.month % 12 + 1, 1)
