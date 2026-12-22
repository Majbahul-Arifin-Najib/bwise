"""The shared Claude request (claude.py), run through the real SDK against a stand-in API."""
import time

import pytest
from pydantic import BaseModel

from app import claude
from app.claude import AiUnavailable
from claude_api_fake import error, install, message


class Answer(BaseModel):
    text: str
    count: int


def ask(**changes):
    options = dict(
        model="claude-test", system="Be brief.", messages=[{"role": "user", "content": "Hello"}],
        output_format=Answer, max_tokens=1000, effort="low", deadline=time.monotonic() + 100, call_timeout=60,
    )
    options.update(changes)
    return claude.ask(**options)


def test_sends_the_request_and_reads_the_answer(monkeypatch):
    requests, answers = install(monkeypatch)
    answers.append(message({"text": "hi", "count": 2}, model="claude-test-1"))
    answer, model = ask()
    assert answer == Answer(text="hi", count=2) and model == "claude-test-1"
    sent = requests[0]
    assert sent["key"] == "test-claude-key"
    body = sent["body"]
    assert body["model"] == "claude-test" and body["max_tokens"] == 1000 and body["system"] == "Be brief."
    assert body["messages"] == [{"role": "user", "content": "Hello"}]
    assert body["output_config"]["effort"] == "low"
    assert body["output_config"]["format"]["type"] == "json_schema"
    assert set(body["output_config"]["format"]["schema"]["properties"]) == {"text", "count"}
    assert 0 < sent["read_timeout"] <= 60


def test_without_a_key_nothing_is_sent(monkeypatch):
    requests, _ = install(monkeypatch)
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    with pytest.raises(AiUnavailable, match="ANTHROPIC_API_KEY"):
        ask()
    assert requests == []


@pytest.mark.parametrize("first", [error(529, "overloaded_error", "Overloaded"), error(429, "rate_limit_error"),
                                   error(500, "api_error")])
def test_busy_service_is_tried_once_more(monkeypatch, first):
    requests, answers = install(monkeypatch)
    answers.extend([first, message({"text": "ok", "count": 1})])
    assert ask()[0].text == "ok" and len(requests) == 2


@pytest.mark.parametrize("response, status, words", [
    (error(529, "overloaded_error", "Overloaded"), 503, "busy"),
    (error(429, "rate_limit_error"), 429, "Too many AI requests"),
])
def test_busy_twice_gives_up(monkeypatch, response, status, words):
    requests, answers = install(monkeypatch)
    answers.extend([response, response])
    with pytest.raises(AiUnavailable, match=words) as caught:
        ask()
    assert caught.value.status == status and len(requests) == 2


@pytest.mark.parametrize("response, words, status", [
    (error(401, "authentication_error", "invalid x-api-key"), "rejected the API key", 503),
    (error(403, "permission_error"), "no access to claude-test", 503),
    (error(404, "not_found_error", "model: claude-test"), "model claude-test was not found", 503),
    (error(400, "invalid_request_error", "Your credit balance is too low to access the Anthropic API."),
     "no credit left", 402),
    (error(400, "invalid_request_error", "messages: bad"), "returned an error", 503),
])
def test_errors_that_are_not_retried(monkeypatch, response, words, status):
    requests, answers = install(monkeypatch)
    answers.append(response)
    with pytest.raises(AiUnavailable, match=words) as caught:
        ask()
    assert caught.value.status == status and len(requests) == 1


def test_error_messages_never_show_the_key(monkeypatch):
    _, answers = install(monkeypatch, key="sk-ant-secret-value")
    answers.append(error(401, "authentication_error", "invalid x-api-key"))
    with pytest.raises(AiUnavailable) as caught:
        ask()
    assert "sk-ant-secret-value" not in caught.value.message


def test_timeout_and_unreachable(monkeypatch):
    _, answers = install(monkeypatch)
    answers.append("timeout")
    with pytest.raises(AiUnavailable, match="took too long"):
        ask()
    answers.append("unreachable")
    with pytest.raises(AiUnavailable, match="Cannot reach"):
        ask()


def test_each_try_fits_in_the_time_left(monkeypatch):
    requests, answers = install(monkeypatch)
    answers.append(message({"text": "ok", "count": 1}))
    ask(deadline=time.monotonic() + 45, call_timeout=240)
    assert requests[0]["read_timeout"] <= 40


def test_no_request_when_the_time_is_nearly_up(monkeypatch):
    requests, _ = install(monkeypatch)
    with pytest.raises(AiUnavailable, match="took too long"):
        ask(deadline=time.monotonic() + 5)
    assert requests == []


@pytest.mark.parametrize("response, words", [
    (message({"text": "cut", "count": 1}, stop_reason="max_tokens"), "could not finish"),
    (message("I can't help with that.", stop_reason="refusal"), "could not"),
    (message('{"text": "missing count"}'), "could not be read"),
    (message("not json at all"), "could not be read"),
])
def test_unfinished_or_unreadable_answers(monkeypatch, response, words):
    _, answers = install(monkeypatch)
    answers.append(response)
    with pytest.raises(AiUnavailable, match=words):
        ask()
