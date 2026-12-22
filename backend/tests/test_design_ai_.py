"""Feature 3.7: the Gemini request behind the AI design suggestion. A fake client stands in for Gemini."""
import json
import time
from types import SimpleNamespace

import httpx2 as httpx
import pytest
from google.genai import _interactions_errors as errors

from app import design_ai_
from app.design_ai_ import AiUnavailable
from design_sample_ import BRIEF, design

REQUEST = httpx.Request("POST", "https://generativelanguage.googleapis.com/v1beta/interactions")


def status_error(code):
    return errors.APIStatusError(f"error {code}", response=httpx.Response(code, request=REQUEST), body=None)


def done(layout=None, status="completed"):
    return SimpleNamespace(status=status, output_text=json.dumps(layout or design()))


@pytest.fixture
def gemini(monkeypatch):
    """Queues answers (an interaction or an exception) and records every request."""
    calls, answers = [], []

    class Interactions:
        def create(self, **request):
            calls.append(request)
            answer = answers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer

    class Client:
        def __init__(self, api_key):
            assert api_key == "test-key"
            self.interactions = Interactions()

        def close(self):
            pass

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    for name in ("GEMINI_MODEL", "GEMINI_FALLBACK_MODEL", "GEMINI_DESIGN_MODEL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(design_ai_.genai, "Client", Client)
    monkeypatch.setattr(design_ai_.time, "sleep", lambda seconds: None)
    return calls, answers


def test_without_a_key_it_says_how_to_set_it_up(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(AiUnavailable, match="GEMINI_API_KEY"):
        design_ai_.suggest_design(BRIEF)


def test_asks_the_design_model_for_a_layout_in_the_schema(gemini):
    calls, answers = gemini
    answers.append(done())
    layout, model = design_ai_.suggest_design(BRIEF)
    assert layout == json.loads(json.dumps(design())) and model == "gemini-3.5-flash"
    request = calls[0]
    assert request["model"] == "gemini-3.5-flash" and request["store"] is False
    assert request["generation_config"]["thinking_level"] == "low"
    assert request["system_instruction"] == design_ai_.SYSTEM
    assert request["response_format"]["schema"] == design_ai_.Design.model_json_schema()
    assert json.dumps(BRIEF, ensure_ascii=False) in request["input"] and "previous layout" not in request["input"]
    assert 0 < request["timeout"] <= design_ai_.CALL_TIMEOUT_SECONDS


def test_a_fix_sends_the_previous_layout_and_the_problems(gemini):
    calls, answers = gemini
    answers.append(done())
    design_ai_.suggest_design(BRIEF, problems=["Kitchen overlaps Bedroom 2."], previous={"floors": [], "why": []})
    assert 'Your previous layout (JSON):\n{"floors": [], "why": []}' in calls[0]["input"]
    assert calls[0]["input"].endswith("- Kitchen overlaps Bedroom 2.")


def test_design_model_can_be_chosen(gemini, monkeypatch):
    calls, answers = gemini
    monkeypatch.setenv("GEMINI_DESIGN_MODEL", "gemini-3.1-pro-preview")
    answers.append(done())
    assert design_ai_.suggest_design(BRIEF)[1] == "gemini-3.1-pro-preview"
    assert design_ai_._design_models() == ["gemini-3.1-pro-preview", "gemini-3.5-flash-lite", "gemini-3.5-flash"]


def test_busy_model_is_tried_again_then_the_next_model(gemini):
    calls, answers = gemini
    answers.extend([status_error(503), status_error(503), done()])
    assert design_ai_.suggest_design(BRIEF)[1] == "gemini-3.5-flash-lite"
    assert [call["model"] for call in calls] == ["gemini-3.5-flash", "gemini-3.5-flash", "gemini-3.5-flash-lite"]


def test_missing_model_moves_straight_to_the_next(gemini):
    calls, answers = gemini
    answers.extend([status_error(404), done()])
    assert design_ai_.suggest_design(BRIEF)[1] == "gemini-3.5-flash-lite" and len(calls) == 2


def test_quota_on_every_model_is_429(gemini):
    _, answers = gemini
    answers.extend([status_error(429)] * 4)
    with pytest.raises(AiUnavailable, match="quota") as caught:
        design_ai_.suggest_design(BRIEF)
    assert caught.value.status == 429


def test_rejected_key(gemini):
    calls, answers = gemini
    answers.append(status_error(403))
    with pytest.raises(AiUnavailable, match="rejected the API key"):
        design_ai_.suggest_design(BRIEF)
    assert len(calls) == 1


def test_timeouts_move_on_then_say_it_took_too_long(gemini):
    calls, answers = gemini
    answers.extend([errors.APITimeoutError(request=REQUEST), errors.APITimeoutError(request=REQUEST)])
    with pytest.raises(AiUnavailable, match="too long"):
        design_ai_.suggest_design(BRIEF)
    assert [call["model"] for call in calls] == ["gemini-3.5-flash", "gemini-3.5-flash-lite"]


def test_no_call_when_the_time_is_nearly_up(gemini):
    calls, _ = gemini
    with pytest.raises(AiUnavailable, match="too long"):
        design_ai_.suggest_design(BRIEF, deadline=time.monotonic() + 10)
    assert calls == []


def test_unreachable(gemini):
    _, answers = gemini
    answers.append(errors.APIConnectionError(request=REQUEST))
    with pytest.raises(AiUnavailable, match="Cannot reach"):
        design_ai_.suggest_design(BRIEF)


@pytest.mark.parametrize("answer", [done(status="incomplete"), SimpleNamespace(status="completed", output_text="{")])
def test_unfinished_or_unreadable_layout(gemini, answer):
    _, answers = gemini
    answers.append(answer)
    with pytest.raises(AiUnavailable):
        design_ai_.suggest_design(BRIEF)
