"""Tests for the AI settings. They ask no AI."""
import json
import os
import subprocess
import sys

import pytest

import pages


def look(code, **more):
    """Start fresh with other settings, like the server does."""
    env = {**os.environ, "AI_ADDRESS": "", "AI_PROVIDER": "", "AI_KEY": "", **more}
    done = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, check=True)
    return json.loads(done.stdout)


ONLINE = {"AI_ADDRESS": "https://openrouter.ai/api/v1", "AI_PROVIDER": "coreweave"}


def test_online_only_one_company_and_nothing_is_kept():
    sent = look("import ai, json; print(json.dumps(ai.extras()))", **ONLINE)["extra_body"]
    assert sent["provider"]["only"] == ["coreweave"]
    assert sent["provider"]["zdr"] is True and sent["provider"]["data_collection"] == "deny"


def test_on_my_mac_nothing_changes():
    assert look("import ai, json; print(json.dumps(ai.extras()))") == {"reasoning_effort": "none"}


@pytest.mark.parametrize("code", pages.LANGUAGES)
def test_privacy_page_says_where_the_ai_is(code):
    ask = f"import json, pages; print(json.dumps(pages.build('legal', '{code}').replace('&#39;', chr(39))))"
    local = pages.WORDS[code]["legal.ai.local"]
    assert local in look(ask)
    online = look(ask, **ONLINE)
    assert local not in online and "CoreWeave" in online and "USA" in online


def test_hosting_company_only_online():
    ask = "import json, pages; print(json.dumps(pages.build('legal', 'en')))"
    assert "Hosting provider" not in look(ask, SITE_URL="http://localhost:8002")
    assert "Hosting provider: Hostinger" in look(ask, SITE_URL="https://authhound.syskko.com")
