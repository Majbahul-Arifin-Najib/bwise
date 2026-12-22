"""Sends one request to Claude (Anthropic) and reads the answer in a fixed shape.

Both AI features use it: the budget suggestion (ai.py) and the 3D design suggestion (design_ai_.py).
Set ANTHROPIC_API_KEY in backend/.env, and online in the hosting site's environment variables.
Every request has a deadline, because Vercel's free plan stops a request after 300 seconds.
"""
import logging
import os
import time

import anthropic
from pydantic import ValidationError

from . import ApiError

MIN_CALL_SECONDS = 20
RETRY_DELAY_SECONDS = 2
NOT_SET_UP = (
    "AI suggestions are not set up. Add ANTHROPIC_API_KEY to backend/.env (online: to the hosting site's "
    "environment variables) and restart the app."
)
TOO_LONG = "The AI took too long to answer. Please try again in a moment."
BUSY = "The AI service is busy right now. Please try again in a minute."
RATE_LIMITED = "Too many AI requests at once. Please try again in a minute."
NO_CREDIT = (
    "The Anthropic account behind ANTHROPIC_API_KEY has no credit left. Add credit in the Claude Console "
    "(platform.claude.com), then try again."
)
REJECTED_KEY = "Claude rejected the API key. Check ANTHROPIC_API_KEY."
UNREACHABLE = "Cannot reach the AI service. Check the internet connection and try again."
UNREADABLE = "The AI's answer could not be read. Please try again."
UNFINISHED = "The AI could not finish its answer. Please try again."
OTHER = "The AI service returned an error. Please try again later."
logger = logging.getLogger(__name__)


class AiUnavailable(ApiError):
    def __init__(self, message, status=503):
        super().__init__(message, status)


def _is_out_of_credit(error):
    return isinstance(error, anthropic.PaymentRequiredError) or "credit balance" in str(error).lower()


def ask(*, model, system, messages, output_format, max_tokens, effort, deadline, call_timeout):
    """Returns (the answer as an `output_format` object, the model that wrote it).

    `deadline` is a time.monotonic() value the request has to finish by; each try waits at most
    `call_timeout` seconds. A busy or rate-limited service is tried once more. Raises AiUnavailable
    with a message for the page.
    """
    api_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not api_key:
        raise AiUnavailable(NOT_SET_UP)

    client = anthropic.Anthropic(api_key=api_key, max_retries=0)
    try:
        for attempt in (1, 2):
            remaining = deadline - time.monotonic()
            if remaining < MIN_CALL_SECONDS:
                raise AiUnavailable(TOO_LONG)
            started = time.monotonic()
            try:
                response = client.messages.parse(
                    model=model,
                    max_tokens=max_tokens,
                    system=system,
                    messages=messages,
                    output_format=output_format,
                    output_config={"effort": effort},
                    timeout=min(call_timeout, remaining - 5),
                )
                logger.warning("Claude request done: model=%s attempt=%s seconds=%.1f stop=%s",
                               model, attempt, time.monotonic() - started, response.stop_reason)
                break
            except (anthropic.RateLimitError, anthropic.InternalServerError) as error:
                logger.warning("Claude request failed: model=%s attempt=%s status=%s",
                               model, attempt, error.status_code)
                if attempt == 2:
                    raise
                time.sleep(RETRY_DELAY_SECONDS)
    except anthropic.AuthenticationError as error:
        raise AiUnavailable(REJECTED_KEY) from error
    except anthropic.PermissionDeniedError as error:
        raise AiUnavailable(f"Claude refused the request: this API key has no access to {model}.") from error
    except anthropic.NotFoundError as error:
        raise AiUnavailable(f"The Claude model {model} was not found. Check the model name in the settings.") from error
    except anthropic.RateLimitError as error:
        raise AiUnavailable(RATE_LIMITED, 429) from error
    except anthropic.InternalServerError as error:
        raise AiUnavailable(BUSY) from error
    except anthropic.APITimeoutError as error:
        logger.warning("Claude request timed out: model=%s", model)
        raise AiUnavailable(TOO_LONG) from error
    except anthropic.APIConnectionError as error:
        raise AiUnavailable(UNREACHABLE) from error
    except anthropic.APIStatusError as error:
        logger.warning("Claude request failed: model=%s status=%s", model, error.status_code)
        if _is_out_of_credit(error):
            raise AiUnavailable(NO_CREDIT, 402) from error
        raise AiUnavailable(OTHER) from error
    except (ValidationError, ValueError) as error:
        # The answer was cut off or was not in the requested shape.
        logger.warning("Claude answer could not be read: model=%s error=%s", model, type(error).__name__)
        raise AiUnavailable(UNREADABLE) from error
    finally:
        client.close()

    if response.stop_reason in ("refusal", "max_tokens") or response.parsed_output is None:
        logger.warning("Claude did not finish: model=%s stop=%s", model, response.stop_reason)
        raise AiUnavailable(UNFINISHED)
    return response.parsed_output, response.model
