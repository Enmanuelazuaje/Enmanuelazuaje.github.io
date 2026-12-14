"""
Ask a database questions in plain English or Spanish. Claude writes the SQL; this code makes sure
that SQL can only read.

Three independent layers of protection, so one mistake is never enough:
  1. Static check: a single SELECT/WITH statement, no write or admin keywords.
  2. SQLite authorizer: the engine itself denies anything other than reading.
  3. Read-only connection (mode=ro) plus a row limit and a time limit.

Usage:
    ant auth login            # or set ANTHROPIC_API_KEY
    python text_to_sql.py "¿Qué 5 productos generaron más ingresos en marzo?"
"""

from __future__ import annotations

import json
import re
import sqlite3
import sys
import time
from dataclasses import dataclass
from pathlib import Path

MODEL = "claude-opus-5-5"
DB_PATH = Path(__file__).parent / "data" / "shop.db"
MAX_ROWS = 200
TIMEOUT_SECONDS = 5.0

FORBIDDEN = re.compile(
    r"\b(insert|update|delete|drop|alter|create|replace|truncate|attach|detach|pragma|vacuum|reindex|grant|revoke)\b|\bpragma_\w+",
    re.IGNORECASE,
)

ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "sql": {"type": "string", "description": "One SQLite SELECT statement, or empty if the question cannot be answered"},
        "explanation": {"type": "string", "description": "One or two sentences on how the query answers the question"},
        "answerable": {"type": "boolean"},
    },
    "required": ["sql", "explanation", "answerable"],
    "additionalProperties": False,
}

SYSTEM_PROMPT = """You translate business questions into SQLite queries for an online shop's analytics database.

Write one read-only SELECT statement (CTEs allowed) against the schema below. Use only tables and columns that
exist in it. Prefer explicit JOINs, readable aliases and ORDER BY for rankings. Dates are ISO-8601 text, so use
strftime() or date() for date logic. Money columns are in USD.

If the question cannot be answered from this schema, or asks to change data, set answerable to false and leave
sql empty. Reply in the language of the question for the explanation.

Schema:
{schema}"""


class UnsafeQueryError(ValueError):
    """Raised when generated SQL fails a safety check."""


@dataclass
class Answer:
    question: str
    sql: str
    explanation: str
    columns: list[str]
    rows: list[tuple]


# ------------------------------------------------------------------ schema
def describe_schema(conn: sqlite3.Connection) -> str:
    """Compact schema text for the prompt: CREATE statements as stored by SQLite."""
    rows = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()
    return "\n\n".join(r[0] for r in rows)


# ------------------------------------------------------------------ safety
def _strip_comments_and_strings(sql: str) -> str:
    sql = re.sub(r"--[^\n]*", " ", sql)
    sql = re.sub(r"/\*.*?\*/", " ", sql, flags=re.DOTALL)
    return re.sub(r"'(?:[^']|'')*'", "''", sql)


def validate_sql(sql: str) -> str:
    """Layer 1. Returns the cleaned statement or raises UnsafeQueryError."""
    cleaned = sql.strip().rstrip(";").strip()
    if not cleaned:
        raise UnsafeQueryError("empty query")
    code = _strip_comments_and_strings(cleaned)
    if ";" in code:
        raise UnsafeQueryError("only one statement is allowed")
    if not re.match(r"^\s*(select|with)\b", code, re.IGNORECASE):
        raise UnsafeQueryError("only SELECT queries are allowed")
    hit = FORBIDDEN.search(code)
    if hit:
        raise UnsafeQueryError(f"forbidden keyword: {hit.group(0).upper()}")
    return cleaned


def _read_only_authorizer(action, *_args):
    """Layer 2. SQLite calls this for every operation while compiling the statement."""
    allowed = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE}
    return sqlite3.SQLITE_OK if action in allowed else sqlite3.SQLITE_DENY


def open_read_only(path: Path) -> sqlite3.Connection:
    """Layer 3. The file is opened read-only by the OS-level URI flag."""
    conn = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    conn.set_authorizer(_read_only_authorizer)
    return conn


def run_query(conn: sqlite3.Connection, sql: str, max_rows: int = MAX_ROWS,
              timeout: float = TIMEOUT_SECONDS) -> tuple[list[str], list[tuple]]:
    safe = validate_sql(sql)
    deadline = time.monotonic() + timeout
    conn.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 10_000)
    try:
        cur = conn.execute(safe)
        rows = cur.fetchmany(max_rows)
    except sqlite3.DatabaseError as e:
        if "not authorized" in str(e):
            raise UnsafeQueryError("blocked by the database authorizer") from e
        if "interrupted" in str(e):
            raise UnsafeQueryError(f"query exceeded {timeout:.0f}s") from e
        raise
    finally:
        conn.set_progress_handler(None, 0)
    return [d[0] for d in cur.description], rows


# ------------------------------------------------------------------ Claude
def generate_sql(client, question: str, schema: str) -> dict:
    """Asks Claude for SQL. Returns the parsed {sql, explanation, answerable} object."""
    response = client.beta.messages.create(
        model=MODEL,
        max_tokens=16000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",  # if a safety classifier declines, the API retries on a fallback model
        thinking={"type": "adaptive"},
        output_config={"effort": "medium", "format": {"type": "json_schema", "schema": ANSWER_SCHEMA}},
        system=SYSTEM_PROMPT.format(schema=schema),
        messages=[{"role": "user", "content": question}],
    )
    if response.stop_reason == "refusal":
        raise RuntimeError("the model declined this question")
    if response.stop_reason == "max_tokens":
        raise RuntimeError("the response was cut off; try a narrower question")
    text = next(b.text for b in response.content if b.type == "text")
    return json.loads(text)


def ask(question: str, client=None, db_path: Path = DB_PATH) -> Answer:
    if client is None:
        import anthropic
        client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY or an `ant auth login` profile
    conn = open_read_only(db_path)
    try:
        result = generate_sql(client, question, describe_schema(conn))
        if not result.get("answerable") or not result.get("sql"):
            return Answer(question, "", result.get("explanation", ""), [], [])
        columns, rows = run_query(conn, result["sql"])
        return Answer(question, result["sql"], result["explanation"], columns, rows)
    finally:
        conn.close()


def format_table(columns: list[str], rows: list[tuple]) -> str:
    if not columns:
        return "(no results)"
    cells = [[str(c) for c in columns]] + [["" if v is None else str(v) for v in r] for r in rows]
    widths = [max(len(row[i]) for row in cells) for i in range(len(columns))]
    lines = [" | ".join(v.ljust(w) for v, w in zip(row, widths)) for row in cells]
    lines.insert(1, "-+-".join("-" * w for w in widths))
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 1
    import anthropic

    if not DB_PATH.exists():
        import build_db
        build_db.build(DB_PATH)
    try:
        a = ask(" ".join(argv[1:]))
    except UnsafeQueryError as e:
        print(f"Query rejected: {e}")
        return 2
    except anthropic.AuthenticationError:
        print("No credentials. Run `ant auth login` or set ANTHROPIC_API_KEY.")
        return 1
    except anthropic.RateLimitError:
        print("Rate limited. Try again in a minute.")
        return 1
    except anthropic.APIConnectionError:
        print("Network error reaching the Claude API.")
        return 1
    except anthropic.APIStatusError as e:
        print(f"API error {e.status_code}: {e.message}")
        return 1
    print(a.explanation)
    if a.sql:
        print(f"\nSQL:\n{a.sql}\n")
        print(format_table(a.columns, a.rows))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
