"""Atomic, shared provider-attempt budgets. No prompt, key or user data is stored."""

from contextlib import contextmanager
from datetime import datetime, timezone
import os
from pathlib import Path
import sqlite3
from uuid import uuid4


class BudgetBlocked(RuntimeError):
    pass


@contextmanager
def ledger():
    dsn = os.getenv("AI_USAGE_DATABASE_URL")
    path = os.getenv("AI_USAGE_SQLITE")
    if os.getenv("RENDER"):
        # Ephemeral disks cannot enforce a lifetime cap across deploys.
        dsn = alpha_ledger_dsn()
        path = None
    if bool(dsn) == bool(path):
        raise BudgetBlocked("Configure one usage ledger")
    if dsn:
        import psycopg

        db = psycopg.connect(dsn, connect_timeout=4)
    else:
        if not Path(path).is_absolute():
            raise BudgetBlocked("Use an absolute ledger path")
        db = sqlite3.connect(path, timeout=5)
    try:
        with db:
            if dsn:
                db.execute("SELECT pg_advisory_xact_lock(825493007)")
            else:
                db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE IF NOT EXISTS ayurbiome_ai_usage(
                request_id TEXT PRIMARY KEY, day_utc TEXT NOT NULL, provider TEXT NOT NULL,
                prompt_bytes INTEGER NOT NULL, input_tokens INTEGER, output_tokens INTEGER)""")
            yield lambda sql, args=(): db.execute(
                sql.replace("?", "%s") if dsn else sql, args
            )
    finally:
        db.close()


def reserve(provider, size):
    """Charge before network I/O. Even a timeout may cost money."""
    try:
        lifetime = int(os.getenv("AI_TOTAL_CALL_LIMIT", "0"))
        daily = int(os.getenv("AI_DAILY_CALL_LIMIT", "0"))
        if "OPENAI_TEST_CALL_LIMIT" in os.environ:
            lifetime = min(lifetime, 20, int(os.environ["OPENAI_TEST_CALL_LIMIT"]))
        if min(lifetime, daily) <= 0 or not 0 < size <= 60000:
            raise BudgetBlocked("Generation disabled or input too large")
        request_id = uuid4().hex
        day = datetime.now(timezone.utc).date().isoformat()
        with ledger() as execute:
            total, today = execute(
                """SELECT count(*),count(CASE WHEN day_utc=? THEN 1 END)
                                      FROM ayurbiome_ai_usage""",
                (day,),
            ).fetchone()
            if total >= lifetime or today >= daily:
                raise BudgetBlocked("Generation allowance exhausted")
            execute(
                """INSERT INTO ayurbiome_ai_usage(request_id,day_utc,provider,prompt_bytes)
                       VALUES(?,?,?,?)""",
                (request_id, day, provider, size),
            )
        return request_id
    except BudgetBlocked:
        raise
    except Exception:
        raise BudgetBlocked("Usage controls unavailable") from None


def record_tokens(request_id, inputs, outputs):
    if not all(type(n) is int and 0 <= n <= 10**8 for n in (inputs, outputs)):
        return
    try:
        with ledger() as execute:
            execute(
                "UPDATE ayurbiome_ai_usage SET input_tokens=?, output_tokens=? WHERE request_id=?",
                (inputs, outputs, request_id),
            )
    except Exception:
        # The reservation is already durable. Never retry a paid call to log telemetry.
        return


def alpha_ledger_dsn():
    from urllib.parse import urlsplit

    dsn = os.getenv("ALPHA_USAGE_DATABASE_URL", "")
    if not dsn or dsn in (
        os.getenv("DATABASE_URL"),
        os.getenv("AI_USAGE_DATABASE_URL"),
    ):
        return None
    url = urlsplit(dsn)
    if (
        url.scheme not in ("postgres", "postgresql")
        or not url.hostname
        or url.path != "/ayurbiome_alpha_usage"
        or url.query
        or url.fragment
    ):
        return None
    return dsn + "?sslmode=require"
