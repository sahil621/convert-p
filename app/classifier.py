"""Classifies document text into one of the configured categories using a
locally-running Ollama model. No network calls leave the machine.
"""

from __future__ import annotations

import json
import re

from app.config import RoutingConfig, Settings
from app.models import ClassificationResult

# Keep prompts to a model-friendly length; long documents get truncated
# with a note, since we only need enough content to classify, not the
# full text.
MAX_CHARS_FOR_PROMPT = 6000


class ClassifierError(Exception):
    """Raised when the local model can't be reached or returns something
    we can't parse into a classification."""


def build_prompt(text: str, config: RoutingConfig) -> str:
    category_lines = "\n".join(
        f"- {c.name}: {c.description}" for c in config.categories
    )
    truncated = text[:MAX_CHARS_FOR_PROMPT]
    if len(text) > MAX_CHARS_FOR_PROMPT:
        truncated += "\n...[truncated]"

    return f"""You are a document classification assistant. Classify the document below
into exactly one of these categories:

{category_lines}

Respond with ONLY a JSON object, no other text, in this exact form:
{{"category": "<one of the category names above>", "confidence": <0.0-1.0>, "reasoning": "<one sentence>"}}

Document:
\"\"\"
{truncated}
\"\"\"
"""


def _parse_model_response(raw: str, valid_categories: list[str]) -> ClassificationResult:
    # Models occasionally wrap JSON in prose or code fences despite instructions;
    # pull out the first {...} block rather than assuming raw is clean JSON.
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if not match:
        raise ClassifierError(f"Model response did not contain JSON: {raw!r}")

    try:
        parsed = json.loads(match.group(0))
    except json.JSONDecodeError as e:
        raise ClassifierError(f"Could not parse model JSON: {e}") from e

    category = parsed.get("category")
    if category not in valid_categories:
        raise ClassifierError(
            f"Model returned unknown category {category!r}, expected one of {valid_categories}"
        )

    try:
        confidence = float(parsed.get("confidence", 0.0))
    except (TypeError, ValueError):
        confidence = 0.0
    confidence = max(0.0, min(1.0, confidence))

    reasoning = str(parsed.get("reasoning", "")).strip()

    return ClassificationResult(category=category, confidence=confidence, reasoning=reasoning)


def classify_text(
    text: str,
    config: RoutingConfig,
    settings: Settings,
    client=None,
) -> ClassificationResult:
    """Classify `text` into one of config's categories.

    `client` is an object exposing `.chat(model=..., messages=..., format=...)`
    matching the `ollama` package's client interface. Injectable for tests;
    defaults to a real ollama.Client talking to settings.ollama_host.
    """
    if client is None:
        import ollama

        client = ollama.Client(host=settings.ollama_host)

    prompt = build_prompt(text, config)

    try:
        response = client.chat(
            model=settings.ollama_model,
            messages=[{"role": "user", "content": prompt}],
            format="json",
        )
    except Exception as e:
        raise ClassifierError(
            f"Could not reach local Ollama model at {settings.ollama_host} "
            f"(model={settings.ollama_model}): {e}"
        ) from e

    content = response["message"]["content"]
    return _parse_model_response(content, config.category_names())
