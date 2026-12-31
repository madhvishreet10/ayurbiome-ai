"""Bounded, stateless OpenAI Responses generation."""

import json
import os
import threading
import urllib.request
from usage_budget import reserve, record_tokens

_slots = threading.BoundedSemaphore(1)


class ProviderBusy(RuntimeError):
    pass


def generate(prompt, *, instructions="", opener=None, max_output_tokens=2048):
    if type(max_output_tokens) is not int or not 16 <= max_output_tokens <= 2048:
        raise ValueError("Invalid output limit")
    key = os.environ.get("OPENAI_API_KEY")
    model = os.environ.get("OPENAI_MODEL", "gpt-4.1-mini")
    if os.getenv("RENDER") and (model != "gpt-4.1-mini" or max_output_tokens > 1100):
        raise ValueError("Outside Alpha budget")
    if not key or not model:
        raise RuntimeError("OpenAI provider not configured")
    if not _slots.acquire(blocking=False):
        raise ProviderBusy("Provider busy")
    try:
        payload = json.dumps(
            {
                "model": model,
                "instructions": instructions,
                "input": prompt,
                "max_output_tokens": max_output_tokens,
                "store": False,
            }
        ).encode()
        request = urllib.request.Request(
            "https://api.openai.com/v1/responses",
            data=payload,
            headers={
                "Authorization": "Bearer " + key,
                "Content-Type": "application/json",
            },
            method="POST",
        )
        request_id = reserve(
            "openai", len(prompt.encode()) + len(instructions.encode())
        )
        with (opener or urllib.request.urlopen)(request, timeout=45) as response:
            data = json.loads(response.read(2_000_000))
        if not isinstance(data, dict):
            raise RuntimeError("Invalid response")
        usage = data.get("usage")
        if isinstance(usage, dict):
            record_tokens(
                request_id, usage.get("input_tokens"), usage.get("output_tokens")
            )
        if data.get("status") != "completed":
            raise RuntimeError("Incomplete OpenAI response")
        result = "\n".join(
            part["text"]
            for item in data.get("output", [])
            if isinstance(item, dict) and item.get("type") == "message"
            for part in item.get("content", [])
            if isinstance(part, dict) and part.get("type") == "output_text"
        )
        if not result.strip():
            raise RuntimeError("Empty OpenAI response")
        return result
    finally:
        _slots.release()


def stream(prompt, *, instructions, opener=None):
    """Yield Responses text deltas. Never retry a reserved call or accept a truncated stream."""
    key = os.environ.get("OPENAI_API_KEY")
    if not key or not _slots.acquire(blocking=False):
        raise ProviderBusy("Generation unavailable")
    try:
        body = json.dumps(
            dict(
                model="gpt-4.1-mini",
                input=prompt,
                instructions=instructions,
                max_output_tokens=1100,
                stream=True,
                store=False,
            )
        ).encode()
        request = urllib.request.Request(
            "https://api.openai.com/v1/responses",
            data=body,
            headers={
                "Authorization": "Bearer " + key,
                "Content-Type": "application/json",
            },
        )
        attempt = reserve("openai", len(prompt.encode()) + len(instructions.encode()))
        with (opener or urllib.request.urlopen)(request, timeout=35) as response:
            total = 0
            for line in response:
                total += len(line)
                if total > 2_000_000:
                    raise ValueError("Oversize response")
                if not line.startswith(b"data:"):
                    continue
                event = json.loads(line[5:])
                kind = event.get("type")
                if kind == "response.output_text.delta":
                    yield event["delta"]
                elif (
                    kind == "response.completed"
                    and event["response"]["status"] == "completed"
                ):
                    usage = event["response"].get("usage") or {}
                    record_tokens(
                        attempt, usage.get("input_tokens"), usage.get("output_tokens")
                    )
                    return
                elif kind in ("error", "response.incomplete", "response.failed"):
                    break
        raise RuntimeError("Incomplete response")
    finally:
        _slots.release()
