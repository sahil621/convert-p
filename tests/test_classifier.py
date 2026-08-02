import json

import pytest

from app.classifier import (
    MAX_CHARS_FOR_PROMPT,
    ClassifierError,
    build_prompt,
    classify_text,
)
from tests.conftest import FakeOllamaClient


class TestBuildPrompt:
    def test_includes_all_category_names_and_descriptions(self, routing_config):
        prompt = build_prompt("some document text", routing_config)
        for category in routing_config.categories:
            assert category.name in prompt
            assert category.description in prompt

    def test_includes_document_text(self, routing_config):
        prompt = build_prompt("UNIQUE_MARKER_TEXT_12345", routing_config)
        assert "UNIQUE_MARKER_TEXT_12345" in prompt

    def test_truncates_long_documents(self, routing_config):
        long_text = "x" * (MAX_CHARS_FOR_PROMPT + 5000)
        prompt = build_prompt(long_text, routing_config)
        assert "[truncated]" in prompt
        # shouldn't just dump the entire 11000+ char doc into the prompt
        assert len(prompt) < len(long_text)

    def test_short_document_not_marked_truncated(self, routing_config):
        prompt = build_prompt("short doc", routing_config)
        assert "[truncated]" not in prompt


class TestClassifyText:
    def test_happy_path(self, routing_config, settings, fake_ollama_client):
        client = fake_ollama_client(category="invoice", confidence=0.87, reasoning="Has line items and a total due.")
        result = classify_text("some invoice text", routing_config, settings, client=client)

        assert result.category == "invoice"
        assert result.confidence == 0.87
        assert result.reasoning == "Has line items and a total due."

    def test_calls_configured_model(self, routing_config, settings, fake_ollama_client):
        client = fake_ollama_client()
        classify_text("text", routing_config, settings, client=client)
        assert client.last_call_kwargs["model"] == settings.ollama_model

    def test_handles_json_wrapped_in_prose(self, routing_config, settings):
        raw = 'Sure, here is my answer:\n{"category": "resume", "confidence": 0.7, "reasoning": "CV format"}\nHope that helps!'
        client = FakeOllamaClient(response_content=raw)
        result = classify_text("text", routing_config, settings, client=client)
        assert result.category == "resume"

    def test_handles_json_in_code_fence(self, routing_config, settings):
        raw = '```json\n{"category": "contract", "confidence": 0.6, "reasoning": "Has terms and signatures"}\n```'
        client = FakeOllamaClient(response_content=raw)
        result = classify_text("text", routing_config, settings, client=client)
        assert result.category == "contract"

    def test_unparseable_response_raises_classifier_error(self, routing_config, settings):
        client = FakeOllamaClient(response_content="I cannot classify this document.")
        with pytest.raises(ClassifierError):
            classify_text("text", routing_config, settings, client=client)

    def test_malformed_json_raises_classifier_error(self, routing_config, settings):
        client = FakeOllamaClient(response_content='{"category": "invoice", "confidence": }')
        with pytest.raises(ClassifierError):
            classify_text("text", routing_config, settings, client=client)

    def test_unknown_category_raises_classifier_error(self, routing_config, settings):
        raw = json.dumps({"category": "not_a_real_category", "confidence": 0.9, "reasoning": "x"})
        client = FakeOllamaClient(response_content=raw)
        with pytest.raises(ClassifierError):
            classify_text("text", routing_config, settings, client=client)

    def test_connection_failure_raises_classifier_error(self, routing_config, settings):
        client = FakeOllamaClient(raise_error=True)
        with pytest.raises(ClassifierError):
            classify_text("text", routing_config, settings, client=client)

    def test_confidence_out_of_range_is_clamped(self, routing_config, settings):
        raw = json.dumps({"category": "invoice", "confidence": 1.5, "reasoning": "x"})
        client = FakeOllamaClient(response_content=raw)
        result = classify_text("text", routing_config, settings, client=client)
        assert result.confidence == 1.0

    def test_negative_confidence_is_clamped(self, routing_config, settings):
        raw = json.dumps({"category": "invoice", "confidence": -0.3, "reasoning": "x"})
        client = FakeOllamaClient(response_content=raw)
        result = classify_text("text", routing_config, settings, client=client)
        assert result.confidence == 0.0

    def test_missing_confidence_defaults_to_zero(self, routing_config, settings):
        raw = json.dumps({"category": "invoice", "reasoning": "x"})
        client = FakeOllamaClient(response_content=raw)
        result = classify_text("text", routing_config, settings, client=client)
        assert result.confidence == 0.0

    def test_missing_reasoning_defaults_to_empty_string(self, routing_config, settings):
        raw = json.dumps({"category": "invoice", "confidence": 0.5})
        client = FakeOllamaClient(response_content=raw)
        result = classify_text("text", routing_config, settings, client=client)
        assert result.reasoning == ""
