"""A stand-in for the Anthropic API. The real SDK talks to it through a mock transport, so no request leaves."""
import json

import anthropic
import httpx2

from app import claude


def message(output, model="claude-test", stop_reason="end_turn"):
    """An API answer whose text is `output` (JSON-encoded unless it is already a string)."""
    text = output if isinstance(output, str) else json.dumps(output)
    return httpx2.Response(200, json={
        "id": "msg_test", "type": "message", "role": "assistant", "model": model,
        "content": [{"type": "text", "text": text}],
        "stop_reason": stop_reason, "stop_sequence": None,
        "usage": {"input_tokens": 1, "output_tokens": 1},
    })


def error(status, kind, text="Something went wrong."):
    return httpx2.Response(status, json={"type": "error", "error": {"type": kind, "message": text}})


def install(monkeypatch, key="test-claude-key"):
    """Returns (requests, answers). Queue a response, "timeout" or "unreachable" in `answers`;
    each request is recorded as {"body", "key", "read_timeout"}."""
    requests, answers = [], []

    def handle(request):
        requests.append({
            "body": json.loads(request.content),
            "key": request.headers.get("x-api-key") or request.headers.get("authorization", "").removeprefix("Bearer "),
            "read_timeout": request.extensions.get("timeout", {}).get("read"),
        })
        answer = answers.pop(0)
        if answer == "timeout":
            raise httpx2.ReadTimeout("timed out", request=request)
        if answer == "unreachable":
            raise httpx2.ConnectError("no route", request=request)
        return answer

    real_client = anthropic.Anthropic

    def client(**options):
        return real_client(**options, http_client=httpx2.Client(transport=httpx2.MockTransport(handle)))

    monkeypatch.setattr(anthropic, "Anthropic", client)
    monkeypatch.setattr(claude.time, "sleep", lambda seconds: None)
    monkeypatch.setenv("ANTHROPIC_API_KEY", key)
    for name in ("CLAUDE_ADVICE_MODEL", "CLAUDE_DESIGN_MODEL"):
        monkeypatch.delenv(name, raising=False)
    return requests, answers
