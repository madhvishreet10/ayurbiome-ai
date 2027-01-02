"""Run only inside isolated_ledger's temporary cluster. No outbound calls."""
import hashlib
import io
import json
import os
import secrets
from unittest.mock import patch


def exercise_session(dsn):
    import alpha_server
    import alpha_access

    def request(path, payload=None, cookie="", expected=200):
        raw = json.dumps(payload).encode()
        env = dict(
            PATH_INFO="/api/" + path,
            REQUEST_METHOD="GET" if payload is None else "POST",
            CONTENT_TYPE="application/json",
            CONTENT_LENGTH=str(len(raw)),
            HTTP_COOKIE=cookie,
        )
        env["wsgi.input"] = io.BytesIO(raw)
        response = {}

        def start(status, headers):
            response.update(headers)
            assert int(status[:3]) == expected, status

        body = b"".join(alpha_server.application(env, start))
        return json.loads(body or b"{}"), response.get("Set-Cookie", "").split(";")[0]

    invite = secrets.token_urlsafe(36)
    config = dict(
        ALPHA_INVITE_SHA256=hashlib.sha256(invite.encode()).hexdigest(),
        OPENAI_API_KEY="fixture",
        ALPHA_GPT="enabled",
        ALPHA_CHAT_FUNDED="no",
    )
    events = (
        b'data: {"type":"response.output_text.delta","delta":"Hello!"}\n'
        b'data: {"type":"response.completed","response":{"status":"completed",'
        b'"usage":{"input_tokens":42,"output_tokens":2}}}\n'
    )
    with (
        patch.dict(os.environ, config),
        patch.object(alpha_access, "alpha_ledger_dsn", return_value=dsn),
        patch("urllib.request.urlopen", return_value=io.BytesIO(events)) as provider,
    ):
        request("ledger-check", {}, expected=403)
        request("session", {"invite": "x" * 48}, expected=403)
        _, cookie = request("session", {"invite": invite})
        assert cookie
        check, _ = request("ledger-check", {}, cookie)
        assert check == dict(verified=True, remaining_cents=10, maximum_attempts=5)
        question = {"question": "Hello"}
        assert not request("converse", question, cookie)[0]["generated"]
        os.environ["ALPHA_CHAT_FUNDED"] = "yes"
        assert not request("converse", question)[0]["generated"]
        provider.assert_not_called()
        assert request("session", cookie=cookie)[0]["enabled"]
        reply, _ = request("converse", question, cookie)
        assert reply["generated"] and reply["answer"] == "Hello!"
        provider.assert_called_once()
        assert request("ledger-check", {}, cookie)[0]["remaining_cents"] == 8
        request("session", {"logout": True}, cookie)
        request("ledger-check", {}, cookie, expected=403)
        print("Private session, funding gate, simulated stream, reservation and logout passed")
