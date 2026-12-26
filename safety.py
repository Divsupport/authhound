"""safety.py - the guard at the door. It checks every visit and adds safety rules to every page."""
import base64
import hashlib
import re
import secrets
from urllib.parse import urlsplit

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse

RULES = {
    "X-Content-Type-Options": "nosniff",                       # a file is never treated as code
    "Referrer-Policy": "same-origin",                          # other websites do not see our addresses
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'"}


def page_rules(html):
    """Only the scripts we wrote may run. Each one gets a fingerprint, and the browser compares it."""
    prints = [base64.b64encode(hashlib.sha256(code.encode()).digest()).decode()
              for code in re.findall(r"<script>(.*?)</script>", html, re.S)]
    scripts = " ".join(f"'sha256-{one}'" for one in prints) or "'none'"
    return (f"default-src 'none'; script-src {scripts}; style-src 'unsafe-inline'; img-src 'self' data:; "
            "connect-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'self'")


def from_elsewhere(headers):
    """Did another website send this? Browsers always tell us with these two headers."""
    if headers.get("sec-fetch-site") in ("cross-site", "same-site"):
        return True
    origin = headers.get("origin")
    return origin is not None and urlsplit(origin).netloc != headers.get("host")


class Guard:
    def __init__(self, app, https=False):
        self.app = app
        self.rules = {**RULES, "Strict-Transport-Security": "max-age=31536000"} if https else RULES

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        number = secrets.token_hex(6)                          # one number for this visit, to find it in the logs
        scope.setdefault("state", {})["request_id"] = number

        async def careful_send(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["X-Request-Id"] = number
                for name, value in self.rules.items():
                    headers.setdefault(name, value)
            await send(message)

        if scope["method"] not in ("GET", "HEAD", "OPTIONS") and from_elsewhere(Headers(scope=scope)):
            refuse = JSONResponse({"error": "This request came from another website."}, 403)
            return await refuse(scope, receive, careful_send)
        await self.app(scope, receive, careful_send)
