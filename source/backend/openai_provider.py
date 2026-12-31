"""OpenAI Responses adapter; disabled unless explicitly configured."""
import json
import os
import urllib.request
import threading

_lock = threading.Lock()
_calls = 0
_slots = threading.BoundedSemaphore(1)

def generate(prompt, *, opener=None):
    global _calls
    key = os.environ.get("OPENAI_API_KEY", "")
    model = os.environ.get("OPENAI_MODEL", "")
    if not key or not model:
        raise RuntimeError("OpenAI provider not configured")
    if len(prompt.encode("utf-8")) > 60000:
        raise ValueError("Prompt exceeds configured size")
    limit = min(20, max(0, int(os.environ.get("OPENAI_TEST_CALL_LIMIT", "0"))))
    with _lock:
        if _calls >= limit:
            raise RuntimeError("OpenAI test allowance exhausted")
        _calls += 1
    if not _slots.acquire(blocking=False):
        raise RuntimeError("OpenAI provider busy")
    try:
        payload = json.dumps({"model":model,"input":prompt,"max_output_tokens":2048,"store":False}).encode()
        request = urllib.request.Request("https://api.openai.com/v1/responses",data=payload,headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"},method="POST")
        with (opener or urllib.request.urlopen)(request,timeout=45) as response:
            data = json.loads(response.read(2000000))
        if data.get("status") != "completed":
            raise RuntimeError("Incomplete OpenAI response")
        result = "\n".join(part["text"] for item in data.get("output",[]) if item.get("type")=="message" for part in item.get("content",[]) if part.get("type")=="output_text")
        if not result.strip():
            raise RuntimeError("Empty OpenAI response")
        return result
    finally:
        _slots.release()
