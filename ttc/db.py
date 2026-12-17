"""Read-only SQL on data/ttc.db with a time limit."""

import re
import sqlite3
import time
from pathlib import Path

AGENT_TABLES = ["delays", "stations", "codes"]

_FORBIDDEN = re.compile(
    r"\b(insert|update|delete|drop|alter|create|replace|attach|detach|pragma|vacuum|reindex|truncate)\b",
    re.IGNORECASE,
)


class UnsafeSQL(ValueError):
    pass


def check_read_only(sql):
    """Allow a single SELECT/WITH statement. Raises UnsafeSQL otherwise."""
    s = sql.strip().rstrip(";").strip()
    if not s:
        raise UnsafeSQL("empty query")
    if ";" in s:
        raise UnsafeSQL("only one statement is allowed")
    if not re.match(r"^(select|with)\b", s, re.IGNORECASE):
        raise UnsafeSQL("only SELECT queries are allowed")
    # strip string literals before looking for write keywords, so WHERE x = 'update' is fine
    no_strings = re.sub(r"'([^']|'')*'", "''", s)
    if _FORBIDDEN.search(no_strings):
        raise UnsafeSQL("query contains a write or admin keyword")
    return s


def connect(db_path):
    """Read-only connection, in case check_read_only misses something."""
    path = Path(db_path).resolve()
    if not path.exists():
        raise FileNotFoundError(
            f"{path} not found. Build it first: python -m ttc build --raw data/raw"
        )
    return sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)


def run_query(con, sql, timeout_s=20.0, max_rows=1000):
    s = check_read_only(sql)
    deadline = time.monotonic() + timeout_s
    con.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 10_000)
    try:
        cur = con.execute(s)
        rows = cur.fetchmany(max_rows)
        cols = [d[0] for d in cur.description] if cur.description else []
    finally:
        con.set_progress_handler(None, 0)
    return cols, [tuple(r) for r in rows]


def schema_ddl(con, tables=AGENT_TABLES):
    """{table: [(column, declared_type), ...]} for the tables the agent may use."""
    out = {}
    for t in tables:
        cols = con.execute(f"PRAGMA table_info({t})").fetchall()
        if not cols:
            raise ValueError(f"table {t} not found in the database")
        out[t] = [(c[1], (c[2] or "").upper() or "ANY") for c in cols]
    return out
