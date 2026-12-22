"""Asks Gemini to explain a project's expected material cost (feature 3.3).

BuildWise calculates the cost facts from saved estimates and marketplace prices. Gemini
explains those facts; it does not calculate or invent prices.
"""
import json
import logging
import os
import time

from google import genai
from google.genai import _interactions_errors as interaction_errors
from pydantic import BaseModel, Field, ValidationError

from . import ApiError

MODEL = "gemini-3.5-flash-lite"
FALLBACK_MODEL = "gemini-3.5-flash"
# Free-tier answers can be slow. Vercel stops a request after 300 seconds, so all tries share 200 seconds.
CALL_TIMEOUT_SECONDS = 90
TOTAL_TIME_BUDGET_SECONDS = 200
MAX_ATTEMPTS_PER_MODEL = 3
RETRY_DELAYS = (1, 2)
RETRYABLE_STATUS_CODES = {429, 503}
TIMEOUT_MESSAGE = "The AI request timed out. Please try again in a moment."
BUSY_MESSAGE = "The AI service is busy right now. Please try again in a moment."
MODEL_UNAVAILABLE_MESSAGE = "The AI model was not found. Please try again in a moment."
QUOTA_MESSAGE = "The AI service quota has been reached. Please try again later."
OTHER_ERROR_MESSAGE = "The AI service returned an error. Please try again."
logger = logging.getLogger(__name__)

SYSTEM = """You help project managers in Bangladesh plan what to spend on construction materials.
You receive every item in one project's estimation, its quantity and unit, the planned budget,
and BuildWise's calculated marketplace price offers.

Write for a busy project manager who is not a cost expert. Plain, short sentences. No jargon.
- Use only the numbers, items, products and sellers in the facts. Never invent a price, product or seller.
- Write amounts as BDT with South Asian digit grouping, for example BDT 85,00,000.
- Explain the expected total material cost and compare it with the planned whole-project budget.
  The planned budget also covers labour, design and other costs.
- Explain why the highest-cost materials matter, at most 5.
- Recommend only cheaper sellers or alternatives present in the facts, and state the savings.
  If there are none, return an empty list.
- Give up to 5 practical ways to reduce costs, such as comparing listed sellers and confirming
  quantity, delivery and material specifications before buying. Do not invent prices or sellers.
- Mention unpriced items, changing prices and what to confirm with sellers before buying.
- summary: at most 3 sentences. budget: 1 or 2 sentences."""


class Driver(BaseModel):
    item: str = Field(description="Item name exactly as in the facts")
    why: str = Field(description="One or two sentences")


class Saving(BaseModel):
    item: str = Field(description="Item name exactly as in the facts")
    suggestion: str = Field(description="Which seller or product to consider and what it saves")


class Advice(BaseModel):
    summary: str
    budget: str
    costDrivers: list[Driver]
    savings: list[Saving]
    recommendations: list[str]
    cautions: list[str]


class AiUnavailable(ApiError):
    def __init__(self, message, status=503):
        super().__init__(message, status)


def _safe_message(message, api_key):
    if not isinstance(message, str) or not message.strip():
        return "The Gemini API returned an error."
    return message.replace(api_key, "[redacted]") if api_key else message


def _model_names():
    primary = os.environ.get("GEMINI_MODEL", "").strip() or MODEL
    fallback = os.environ.get("GEMINI_FALLBACK_MODEL", "").strip() or FALLBACK_MODEL
    return [primary] if fallback == primary else [primary, fallback]


def _compact_offer(offer):
    if not offer:
        return None
    return {
        key: offer[key]
        for key in ("product", "seller", "unitPrice", "total")
        if key in offer
    }


def _compact_facts(facts):
    project = facts.get("project", {})
    expected = facts.get("expectedCost", {})
    return {
        "project": {"plannedBudget": project.get("plannedBudget")},
        "expectedCost": {
            key: expected.get(key)
            for key in (
                "low",
                "high",
                "pricedItems",
                "unpricedItems",
                "shareOfBudgetAtLowest",
                "shareOfBudgetAtHighest",
            )
        },
        "budget": facts.get("budget", {}),
        "items": [
            {
                "name": item.get("name"),
                "quantity": item.get("quantity"),
                "unit": item.get("unit"),
                "status": item.get("status"),
                "lowestOffer": _compact_offer(item.get("lowestOffer")),
                "highestOffer": _compact_offer(item.get("highestOffer")),
            }
            for item in facts.get("items", [])
        ],
        "unpriced": facts.get("unpriced", []),
    }


def _log_attempt_result(model, attempt, started, status, error_type):
    elapsed_ms = round((time.monotonic() - started) * 1000)
    logger.warning(
        "Gemini API attempt result: model=%s attempt=%s elapsed_ms=%s status=%s error_type=%s",
        model,
        attempt,
        elapsed_ms,
        status,
        error_type,
    )


def _failure_message(code):
    if code == 429:
        return QUOTA_MESSAGE, 429
    if code == 503:
        return BUSY_MESSAGE, 503
    if code == 404:
        return MODEL_UNAVAILABLE_MESSAGE, 503
    return OTHER_ERROR_MESSAGE, 503


def _request_interaction(client, facts, models):
    last_code = None
    deadline = time.monotonic() + TOTAL_TIME_BUDGET_SECONDS
    for model_index, model in enumerate(models):
        if model_index:
            logger.warning(
                "Gemini API fallback attempt: status=%s model=%s attempt=%s",
                last_code,
                model,
                1,
            )
        for attempt in range(1, MAX_ATTEMPTS_PER_MODEL + 1):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                logger.warning(
                    "Gemini API total time budget reached: model=%s attempt=%s",
                    model,
                    attempt,
                )
                raise AiUnavailable(TIMEOUT_MESSAGE if last_code == "timeout" else BUSY_MESSAGE)
            logger.warning(
                "Gemini API request attempt: model=%s attempt=%s remaining=%.1fs",
                model,
                attempt,
                remaining,
            )
            started = time.monotonic()
            try:
                interaction = client.interactions.create(
                    model=model,
                    input=json.dumps(_compact_facts(facts), ensure_ascii=False),
                    system_instruction=SYSTEM,
                    generation_config={
                        "max_output_tokens": 4096,
                        "thinking_level": "low",
                    },
                    response_format={
                        "type": "text",
                        "mime_type": "application/json",
                        "schema": Advice.model_json_schema(),
                    },
                    store=False,
                    timeout=min(CALL_TIMEOUT_SECONDS, remaining),
                )
                _log_attempt_result(model, attempt, started, "success", "none")
                return interaction, model
            except (TimeoutError, interaction_errors.APITimeoutError) as error:
                # A slow answer would be just as slow again, so move on to the next model instead.
                _log_attempt_result(model, attempt, started, "timeout", "timeout")
                if model_index < len(models) - 1:
                    last_code = "timeout"
                    break
                raise AiUnavailable(TIMEOUT_MESSAGE) from error
            except interaction_errors.APIError as error:
                code = getattr(error, "status_code", None) or getattr(error, "code", "unknown")
                _log_attempt_result(model, attempt, started, code, str(code))
                if code == 404:
                    if model_index < len(models) - 1:
                        last_code = code
                        break
                    raise AiUnavailable(MODEL_UNAVAILABLE_MESSAGE) from error
                if code not in RETRYABLE_STATUS_CODES:
                    raise
                last_code = code
                if attempt < MAX_ATTEMPTS_PER_MODEL:
                    delay = RETRY_DELAYS[attempt - 1]
                    if remaining <= delay:
                        logger.warning("Gemini API total time budget reached before retry")
                        raise AiUnavailable(BUSY_MESSAGE) from error
                    logger.warning(
                        "Gemini API retry attempt: status=%s model=%s attempt=%s delay=%ss",
                        code,
                        model,
                        attempt + 1,
                        delay,
                    )
                    time.sleep(delay)
                    continue
                if model_index == 0 and len(models) > 1:
                    break
                message, status = _failure_message(code)
                raise AiUnavailable(message, status) from error
            except Exception as error:
                error_type = type(error).__name__
                _log_attempt_result(model, attempt, started, "exception", error_type)
                raise
    raise AssertionError("Gemini API model list unexpectedly exhausted")


def write_advice(facts):
    """Returns (validated advice, model); raises AiUnavailable for API/configuration errors."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise AiUnavailable("AI suggestions are not configured. Add GEMINI_API_KEY to backend/.env and restart.")

    client = None
    try:
        client = genai.Client(api_key=api_key)
        interaction, model = _request_interaction(client, facts, _model_names())
    except interaction_errors.APIError as error:
        message = _safe_message(getattr(error, "message", str(error)), api_key)
        code = getattr(error, "status_code", None) or getattr(error, "code", "unknown")
        logger.warning("Gemini API request failed: status=%s message=%s", code, message)
        if code == 429:
            raise AiUnavailable(QUOTA_MESSAGE, 429) from error
        if code == 503:
            raise AiUnavailable(BUSY_MESSAGE) from error
        if code == 404:
            raise AiUnavailable(MODEL_UNAVAILABLE_MESSAGE) from error
        if code == 403 and "free tier is not available" in message.lower():
            message = (
                "Gemini free-tier access is unavailable for this API project. Use a key from an eligible "
                "free-tier project, or enable billing; paid charges may apply. "
                f"{message}"
            )
            raise AiUnavailable(message) from error
        if code in (401, 403):
            message = f"Gemini rejected the API key or project. Check GEMINI_API_KEY and AI Studio access. {message}"
            raise AiUnavailable(message) from error
        raise AiUnavailable(OTHER_ERROR_MESSAGE) from error
    except (TimeoutError, OSError) as error:
        logger.warning("Could not reach Gemini API: %s", type(error).__name__)
        raise AiUnavailable("Cannot reach the Gemini API. Check the internet connection and try again.") from error
    finally:
        if client is not None:
            client.close()

    try:
        if interaction.status != "completed":
            logger.warning("Gemini interaction did not complete: status=%s", interaction.status)
            raise AiUnavailable(f"Gemini did not complete the suggestion (status: {interaction.status}). Try again.")
        text = interaction.output_text
    except (AttributeError, ValueError) as error:
        logger.warning("Gemini response did not contain readable text: %s", type(error).__name__)
        raise AiUnavailable("Gemini returned a response that could not be read. Try again.") from error
    if not isinstance(text, str) or not text.strip():
        raise AiUnavailable("Gemini returned an empty suggestion. Try again.")
    try:
        advice = Advice.model_validate_json(text)
    except (ValidationError, ValueError) as error:
        logger.warning("Gemini returned an invalid suggestion structure: %s", type(error).__name__)
        raise AiUnavailable("Gemini returned a response that could not be read. Try again.") from error
    return advice.model_dump(), model
