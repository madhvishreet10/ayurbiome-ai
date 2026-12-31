"""Invitation sessions for a single Alpha worker. Never return a service credential."""

import hashlib, hmac, os, re, secrets, threading, time
from usage_budget import alpha_ledger_dsn, available
from http.cookies import SimpleCookie, CookieError

LOCK = threading.Lock()
SESSIONS = {}
COOKIE = "__Host-ayurbiome"
TTL = 3600


def configured():
    return bool(re.fullmatch("[0-9a-f]{64}", os.getenv("ALPHA_INVITE_SHA256", "")))


def session(env):
    try:
        cookies = SimpleCookie(env.get("HTTP_COOKIE", ""))
        value = cookies[COOKIE].value
    except (KeyError, CookieError, ValueError):
        return ""
    return hashlib.sha256(value.encode()).hexdigest()


def authenticated(env):
    with LOCK:
        return configured() and SESSIONS.get(session(env), 0) > time.monotonic()


def login(env, data):
    if data.get("logout") is True:
        with LOCK:
            SESSIONS.pop(session(env), None)
        return f"{COOKIE}=; Max-Age=0; Path=/; Secure; HttpOnly; SameSite=Strict"
    code = data.get("invite")
    if (
        not configured()
        or not isinstance(code, str)
        or not 32 <= len(code) <= 256
        or not hmac.compare_digest(
            hashlib.sha256(code.encode()).hexdigest(), os.environ["ALPHA_INVITE_SHA256"]
        )
    ):
        return None
    now = time.monotonic()
    value = secrets.token_urlsafe(32)
    with LOCK:
        for old in list(SESSIONS):
            if SESSIONS[old] <= now:
                del SESSIONS[old]
        if len(SESSIONS) >= 128:
            return None
        SESSIONS.pop(session(env), None)
        SESSIONS[hashlib.sha256(value.encode()).hexdigest()] = now + TTL
    return f"{COOKIE}={value}; Max-Age={TTL}; Path=/; Secure; HttpOnly; SameSite=Strict"


def gateway(auth):
    token = os.getenv("ALPHA_GATEWAY_TOKEN", "")
    return (
        len(token) >= 32
        and token.isascii()
        and hmac.compare_digest(auth.encode(), ("Bearer " + token).encode())
    )


def ready():
    # New deployment requires a separate explicit funding switch. Never use a production DSN.
    try:
        return bool(
            os.getenv("ALPHA_GPT") == "enabled"
            and os.getenv("ALPHA_CHAT_FUNDED") == "yes"
            and os.getenv("OPENAI_API_KEY")
            and (
                (alpha_ledger_dsn() and not os.getenv("AI_USAGE_SQLITE"))
                if os.getenv("RENDER")
                else (
                    os.path.isabs(os.getenv("AI_USAGE_SQLITE", ""))
                    and not os.getenv("ALPHA_USAGE_DATABASE_URL")
                )
            )
            and not os.getenv("AI_USAGE_DATABASE_URL")
            and (not os.getenv("RENDER") or available())
            and min(
                int(os.getenv(k, "0"))
                for k in ("AI_TOTAL_CALL_LIMIT", "AI_DAILY_CALL_LIMIT")
            )
            > 0
        )
    except ValueError:
        return False
