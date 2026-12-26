"""history.py - the list of a member's cases: search, filter and pages."""
import report

ON_ONE_PAGE = 20
STATES = ["ready", "incomplete", "review", "queued", "running", "failed"]

# the database works out the same word as report.outcome(), so it can filter thousands of cases
STATE = """CASE
    WHEN status = 'waiting' THEN 'queued'
    WHEN status = 'working' THEN 'running'
    WHEN status = 'failed' THEN 'failed'
    WHEN result ? 'findings' THEN CASE
        WHEN jsonb_array_length(result->'findings') = 0
            OR result @> '{"findings": [{"status": "unclear"}]}' THEN 'review'
        WHEN result @> '{"findings": [{"status": "missing"}]}' THEN 'incomplete'
        ELSE 'ready' END
    WHEN result::text LIKE '%% human must look"%%' OR result::text NOT LIKE '%%"rows"%%' THEN 'review'
    WHEN result::text LIKE '%% missing"%%' THEN 'incomplete'
    ELSE 'ready' END"""

FIND = f"""SELECT *, count(*) OVER () AS total FROM (
        SELECT id, user_id, result, created, finished, coalesce(inputs->>'reference', '') AS reference,
               {STATE} AS state FROM jobs WHERE user_id = %s) mine
    WHERE (%s = '' OR state = %s) AND position(lower(%s) IN lower(reference || ' #' || id)) > 0
    ORDER BY id DESC LIMIT %s OFFSET %s"""


def wishes(query):
    """Read the filters from the address, like ?q=case-014&status=ready&page=2. Ignore nonsense."""
    text = " ".join(query.get("q", "").replace("\0", "").split())[:40]
    state = query.get("status", "")
    page = query.get("page", "")
    return {"q": text, "status": state if state in STATES else "",
            "page": int(page) if page.isascii() and page.isdigit() and 0 < int(page[:6]) and len(page) < 6 else 1}


def question(user_id, wish):
    """The values that fill the %s places in FIND, in the same order."""
    return (user_id, wish["status"], wish["status"], wish["q"], ON_ONE_PAGE, (wish["page"] - 1) * ON_ONE_PAGE)


def prepare(rows, day):
    """The rows of the table, ready for the page."""
    ready = []
    for row in rows:
        findings = report.upgrade(row["result"], []) if row["result"] else []
        ready.append({"id": row["id"], "name": row["reference"] or f'#{row["id"]}', "state": row["state"],
                      "met": sum(f["status"] == "met" for f in findings), "total": len(findings),
                      "times": {name: {"iso": row[name].isoformat(), "day": day(row[name].date().isoformat())}
                                if row[name] else None for name in ("created", "finished")}})
    return ready


def page_count(total):
    return max(1, -(-total // ON_ONE_PAGE))
