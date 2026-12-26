"""settings.py - reads config/product.json, the one place for prices, limits and retention."""
import json
import os
from pathlib import Path

PRODUCT = json.loads((Path(__file__).parent / "config" / "product.json").read_text())
PLANS = PRODUCT["plans"]
KEEP = PRODUCT["retention"]
# the privacy page must tell the truth: the address of the AI decides what it says
AI_AT_HOME = "11434" in (os.getenv("AI_ADDRESS") or "11434")
PRODUCT["ai_provider"]["mode"] = "local" if AI_AT_HOME else "external"
if (os.getenv("SITE_URL") or "http://localhost").startswith("http://localhost"):
    PRODUCT["hosting"]["name"] = None                 # your own computer has no hosting company


def price_text(plan):
    """4900 cents becomes: 49 € per month"""
    cents = PLANS[plan]["price_cents"]
    amount = str(cents // 100) if cents % 100 == 0 else f"{cents / 100:.2f}"
    return f"{amount} € per month"


def extra_checks():
    """More checks while you build. This works only on your own computer."""
    at_home = (os.getenv("SITE_URL") or "http://localhost").startswith("http://localhost")
    return int(os.getenv("EXTRA_CHECKS") or 0) if at_home else 0
