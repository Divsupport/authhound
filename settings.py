"""settings.py - reads config/product.json, the one place for prices, limits and retention."""
import json
import os
from pathlib import Path

PRODUCT = json.loads((Path(__file__).parent / "config" / "product.json").read_text())
PLANS = PRODUCT["plans"]
KEEP = PRODUCT["retention"]


def price_text(plan):
    """4900 cents becomes: 49 € per month"""
    cents = PLANS[plan]["price_cents"]
    amount = str(cents // 100) if cents % 100 == 0 else f"{cents / 100:.2f}"
    return f"{amount} € per month"


def extra_checks():
    """More checks while you build. This works only on your own computer."""
    at_home = (os.getenv("SITE_URL") or "http://localhost").startswith("http://localhost")
    return int(os.getenv("EXTRA_CHECKS") or 0) if at_home else 0


def days(number):
    return f"{number} day" if number == 1 else f"{number} days"


def fill(text):
    """Put the real numbers into a page. {{case_days}} becomes: 30 days"""
    for name, number in KEEP.items():
        text = text.replace("{{" + name + "}}", days(number))
    return text
