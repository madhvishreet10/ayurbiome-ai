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
def ledger(*, bootstrap=False, on_connected=None):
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

        db = psycopg.connect(dsn, connect_timeout=4, prepare_threshold=None)
    else:
        if not Path(path).is_absolute():
            raise BudgetBlocked("Use an absolute ledger path")
        db = sqlite3.connect(path, timeout=5)
    try:
        if on_connected is not None:
            on_connected()
        with db:
            if os.getenv("RENDER"):
                db.execute("SET LOCAL statement_timeout='4s'")
                db.execute("SET LOCAL search_path=pg_catalog,public,pg_temp")
                identity = db.execute("""SELECT current_database(),current_user,rolsuper,rolcreatedb,
                    rolcreaterole,rolbypassrls FROM pg_roles WHERE rolname=current_user""").fetchone()
                if identity != (
                    "ayurbiome_alpha_usage",
                    "ayurbiome_alpha_user",
                    False,
                    False,
                    False,
                    False,
                ):
                    raise BudgetBlocked("identity")
            if dsn:
                db.execute("SELECT pg_advisory_xact_lock(825493007)")
            else:
                db.execute("BEGIN IMMEDIATE")
            hosted = bool(os.getenv("RENDER"))
            table = "ayurbiome_ai_usage"
            if hosted:
                # Under the advisory lock, never fork or shadow an existing budget.
                locations = db.execute("""
                    SELECT n.nspname FROM pg_class c JOIN pg_namespace n
                    ON n.oid=c.relnamespace WHERE c.relname='ayurbiome_ai_usage'
                """).fetchall()
                if not locations and bootstrap:
                    # No IF NOT EXISTS: an empty existing schema requires review.
                    db.execute("CREATE SCHEMA alpha_budget")
                    db.execute("REVOKE ALL ON SCHEMA alpha_budget FROM PUBLIC")
                    locations = [("alpha_budget",)]
                if locations == [("alpha_budget",)]:
                    db.execute("SET LOCAL search_path=pg_catalog,alpha_budget,pg_temp")
                    table = "alpha_budget.ayurbiome_ai_usage"
                elif locations != [("public",)]:
                    raise BudgetBlocked("permissions")
            if not hosted or (bootstrap and not db.execute(
                "SELECT to_regclass(%s)", (table,)
            ).fetchone()[0]):
                db.execute(f"""CREATE TABLE IF NOT EXISTS {table}(
                request_id TEXT PRIMARY KEY, day_utc TEXT NOT NULL, provider TEXT NOT NULL,
                prompt_bytes INTEGER NOT NULL, input_tokens INTEGER, output_tokens INTEGER)""")
            if hosted:
                secure = db.execute("""SELECT relpersistence='p' AND relkind='r' AND NOT relrowsecurity
                    AND has_table_privilege(oid,'SELECT') AND has_table_privilege(oid,'INSERT')
                    AND has_column_privilege(oid,'input_tokens','UPDATE')
                    AND has_column_privilege(oid,'output_tokens','UPDATE')
                    FROM pg_class WHERE oid=%s::regclass""", (table,)).fetchone()
                if secure != (True,):
                    raise BudgetBlocked("permissions")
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
        if os.getenv("RENDER"):
            if provider != "openai" or size > 12000 or not verified():
                raise BudgetBlocked("Unverified or oversized request")
            provider = CAMPAIGN
        request_id = uuid4().hex
        day = datetime.now(timezone.utc).date().isoformat()
        with ledger() as execute:
            total, today = execute(
                """SELECT count(*),count(CASE WHEN day_utc=? THEN 1 END)
                                      FROM ayurbiome_ai_usage WHERE request_id<>?""",
                (day, PROBE),
            ).fetchone()
            if os.getenv("RENDER") and allowance(execute) < UNIT:
                raise BudgetBlocked("Monetary limit reached")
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


def _dsn_problem(dsn):
    """Only static reason codes may leave this function."""
    from urllib.parse import urlsplit
    import re

    if not dsn:
        return "missing_alpha_url"
    if dsn in (os.getenv("DATABASE_URL"), os.getenv("AI_USAGE_DATABASE_URL")):
        return "shared_database_url"
    if (
        any(c.isspace() for c in dsn)
        or dsn.startswith(("'", '"'))
        or dsn.endswith(("'", '"'))
    ):
        return "whitespace_or_quotes"
    if not dsn.lower().startswith(("postgresql://", "postgres://")):
        return "url_prefix"
    authority = dsn.split("://", 1)[1]
    if "@" in authority:
        credentials = authority.rsplit("@", 1)[0]
        if any(c in credentials for c in "/?#@[]") or re.search(
            r"%(?![0-9a-fA-F]{2})", credentials
        ):
            return "credential_encoding"
    try:
        url = urlsplit(dsn)
        if not url.hostname or url.port == 0:
            return "host_or_port"
    except ValueError:
        return "host_or_port"
    if "#" in dsn:
        return "url_fragment"
    if url.path != "/ayurbiome_alpha_usage":
        return "database_path"
    if url.query not in ("", "sslmode=require", "sslmode=verify-full"):
        return "ssl_parameters"
    return None


def alpha_ledger_dsn():
    dsn = os.getenv("ALPHA_USAGE_DATABASE_URL", "")
    if _dsn_problem(dsn):
        return None
    return (
        dsn
        if "?" in dsn and not dsn.endswith("?")
        else dsn.removesuffix("?") + "?sslmode=require"
    )


# Integer US cents. Previous calls remain reserved regardless of telemetry.
PROBE = "alpha-permission-check-v1"
CAMPAIGN = "openai-alpha-2c-v1"
UNIT = 2
PREVIOUS = 40
LIMIT = 50
_verified_dsn = None


def verified():
    return bool(_verified_dsn and _verified_dsn == alpha_ledger_dsn())


def allowance(execute):
    marker = execute(
        "SELECT provider FROM ayurbiome_ai_usage WHERE request_id=?", (PROBE,)
    ).fetchone()
    if marker != ("nonbillable",):
        raise BudgetBlocked("marker")
    # Unknown older hosted calls could have had 60k input bytes, reserve 4c each.
    used = execute(
        """SELECT COALESCE(SUM(CASE WHEN provider=? THEN 2 ELSE 4 END),0)
                  FROM ayurbiome_ai_usage WHERE request_id<>?""",
        (CAMPAIGN, PROBE),
    ).fetchone()[0]
    return max(0, LIMIT - PREVIOUS - used)


def check_alpha():
    """Check the dedicated Render role only. Never invoke a provider or print errors."""
    global _verified_dsn
    _verified_dsn = None
    stage = "configuration"
    try:
        dsn = alpha_ledger_dsn()
        if (
            not (os.getenv("RENDER") and dsn)
            or os.getenv("AI_USAGE_SQLITE")
            or os.getenv("AI_USAGE_DATABASE_URL")
        ):
            if not os.getenv("RENDER"):
                reason = "outside_render"
            elif os.getenv("AI_USAGE_SQLITE") or os.getenv("AI_USAGE_DATABASE_URL"):
                reason = "conflicting_ledger"
            else:
                reason = _dsn_problem(os.getenv("ALPHA_USAGE_DATABASE_URL", ""))
            return dict(verified=False, stage=stage, reason=reason or "invalid_url")
        stage = "connection"
        nonce = uuid4().int % 100000000
        # Context entry also runs SQL before yielding the executor.
        def connected():
            nonlocal stage
            stage = "setup"

        with ledger(bootstrap=True, on_connected=connected) as sql:
            stage = "write"
            sql(
                """INSERT INTO ayurbiome_ai_usage(request_id,day_utc,provider,prompt_bytes)
                VALUES(?,?,?,0) ON CONFLICT(request_id) DO NOTHING""",
                (PROBE, datetime.now(timezone.utc).date().isoformat(), "nonbillable"),
            )
            sql(
                "UPDATE ayurbiome_ai_usage SET input_tokens=0,output_tokens=? WHERE request_id=? AND provider=?",
                (nonce, PROBE, "nonbillable"),
            )
        stage = "readback"
        with ledger() as sql:
            if sql(
                "SELECT output_tokens FROM ayurbiome_ai_usage WHERE request_id=?",
                (PROBE,),
            ).fetchone() != (nonce,):
                raise BudgetBlocked(stage)
            cents = allowance(sql)
            sql(
                "UPDATE ayurbiome_ai_usage SET output_tokens=0 WHERE request_id=?",
                (PROBE,),
            )
        _verified_dsn = dsn
        return dict(
            verified=True, remaining_cents=cents, maximum_attempts=cents // UNIT
        )
    except Exception as exc:
        if isinstance(exc, BudgetBlocked) and str(exc) in (
            "identity",
            "permissions",
            "marker",
        ):
            stage = str(exc)
        elif getattr(exc, "sqlstate", None) == "42501":
            stage = "permissions"
        if stage in ("connection", "setup", "readback", "write") and not isinstance(exc, BudgetBlocked):
            result = dict(verified=False, stage=stage, reason=_connection_reason(exc))
            if stage == "connection" and result["reason"] == "unclassified":
                _log_connection_shape(dsn, exc)
            return result
        return dict(verified=False, stage=stage)


def _connection_reason(exc):
    """Return allowlisted codes only. libpq startup failures may lack SQLSTATE."""
    state = getattr(exc, "sqlstate", None)
    codes = {
        "28P01": "authentication",
        "28000": "login_policy",
        "3D000": "database_unavailable",
        "53300": "pool_full",
        "57014": "statement_timeout",
        "42P01": "ledger_missing",
        "42703": "ledger_schema",
        "57P03": "server_unavailable",
        "25006": "read_only",
        "3F000": "schema_missing",
        "26000": "prepared_statement",
        "42P05": "prepared_statement",
        "08006": "disconnected",
        "08P01": "protocol_error",
        "0A000": "unsupported_operation",
    }
    if state in codes:
        return codes[state]
    if isinstance(exc, ImportError):
        return "driver_missing"
    message = str(exc).lower()
    for code, terms in [
        ("pooler_secret", ("invalid secret", "invalidsecret")),
        ("pooler_credentials", ("invalid credentials", "invalidcredentials")),
        ("pooler_login_format", ("invalid format for user", "invalid username", "invalid user name")),
        ("pooler_project", ("invalid project", "invalid tenant")),
        ("pooler_database", ("invalid database", "invalid db_name")),
        ("pooler_response", ("invalid response", "invalid message")),
        ("pooler_parameters", ("invalid startup", "invalid parameter")),


        (
            "pooler_routing",
            ("tenant or user not found", "tenant not found", "user not found"),
        ),
        (
            "authentication",
            (
                "authentication failed",
                "password authentication",
                "no password supplied",
                "wrong password",
                "invalid password",
                "sasl authentication",
            ),
        ),
        (
            "pool_full",
            (
                "max client connections",
                "maxclients",
                "too many connections",
                "pool_size",
            ),
        ),
        (
            "dns",
            (
                "could not translate host",
                "name resolution",
                "name or service not known",
                "getaddrinfo",
            ),
        ),
        (
            "tls",
            (
                "certificate verify failed",
                "ssl error",
                "ssl connection",
                "tls handshake",
            ),
        ),
        ("login_policy", ("no pg_hba.conf entry", "not permitted to log in")),
        ("pooler_unavailable", ("authentication query failed", "unable to connect to the database")),
        ("tls", ("server does not support ssl", "ssl syscall error", "ssl negotiation")),
        ("timeout", ("timeout expired", "timed out", "connection timeout")),
        (
            "network",
            ("network is unreachable", "no route to host", "connection refused", "cannot assign requested address"),
        ),
        (
            "pooler_unavailable",
            (
                "circuit breaker",
                "unable to establish connection to upstream",
                "dbhandler",
            ),
        ),
        (
            "url_encoding",
            ("percent-encoded", "invalid uri", "invalid connection option"),
        ),
        ("disconnected", ("closed the connection", "connection reset")),
    ]:
        if any(term in message for term in terms):
            return code
    if "database" in message and "does not exist" in message:
        return "database_unavailable"
    return "unclassified"


def available():
    """Read-only readiness hint. reserve() repeats the checks inside the write lock."""
    if not verified():
        return False
    try:
        with ledger() as sql:
            day = datetime.now(timezone.utc).date().isoformat()
            total, today = sql(
                "SELECT count(*),count(CASE WHEN day_utc=? THEN 1 END) FROM ayurbiome_ai_usage WHERE request_id<>?",
                (day, PROBE),
            ).fetchone()
            return (
                allowance(sql) >= UNIT
                and total < int(os.getenv("AI_TOTAL_CALL_LIMIT", "0"))
                and today < int(os.getenv("AI_DAILY_CALL_LIMIT", "0"))
            )
    except Exception:
        return False


def _log_connection_shape(dsn, exc):
    # Internal diagnostics only. Never emit input strings, identifiers or driver text.
    from urllib.parse import urlsplit, unquote
    import json

    url = urlsplit(dsn)
    host = url.hostname or ""
    role = unquote(url.username or "")
    expected = "ayurbiome_alpha_user"
    msg = str(exc).lower()
    flags = [
        word for word in (
            "secret", "credentials", "format", "user", "db_name", "project",
            "parameter", "startup", "token", "reference", "key", "name", "type",
            "ip address", "disabled", "version", "method", "message", "value",
            "fatal", "error", "failed", "invalid", "password", "authentication",
            "tenant", "pooler", "database", "role", "does not exist", "not found",
            "connection", "ssl", "tls", "handshake", "unexpected", "eof", "timeout",
            "upstream", "client", "server", "circuit", "closed", "denied", "blocked",
            "not allowed", "not supported", "ipv6", "address", "resolve", "port",
            "sasl", "scram", "signature", "encoding", "certificate", "exception",
            "overloaded", "shutdown", "unavailable", "disconnect", "response",
            "no such", "refused", "protocol", "proxy", "permission", "forbidden",
        ) if word in msg
    ]
    print("Alpha connection diagnostics", json.dumps(dict(
        pooler=host.endswith(".pooler.supabase.com"),
        direct=host.startswith("db.") and host.endswith(".supabase.co"),
        port=url.port if url.port in (5432, 6543) else None,
        login="dedicated" if role == expected else (
            "qualified" if role.startswith(expected + ".") else "other"
        ),
        password_present=bool(url.password),
        standard_project_suffix=bool(__import__("re").fullmatch(
            r"[a-z0-9]{20}", role.partition(".")[2]
        )),
        password_bracketed=unquote(url.password or "").startswith("["),
        password_placeholder=unquote(url.password or "").lower() in (
            "your-password", "your_password", "[your-password]", "password"
        ),
        error=next((name for name in (
            "OperationalError", "ProgrammingError", "InterfaceError", "DatabaseError",
            "ValueError", "TypeError", "UnicodeDecodeError", "OSError", "RuntimeError",
        ) if type(exc).__name__ == name), "other"),
        flags=flags,
    )), flush=True)
