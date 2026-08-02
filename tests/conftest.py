from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.config import Category, RoutingConfig, Settings


@pytest.fixture
def routing_config() -> RoutingConfig:
    return RoutingConfig(
        categories=[
            Category(name="invoice", description="Bills and invoices", destination="invoices"),
            Category(name="contract", description="Legal agreements", destination="contracts"),
            Category(name="resume", description="CVs and resumes", destination="resumes"),
            Category(name="other", description="Anything else", destination="other"),
        ],
        webhook_url=None,
    )


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    s = Settings()
    s.routed_files_root = tmp_path / "routed"
    s.audit_log_path = tmp_path / "audit.jsonl"
    s.ollama_host = "http://localhost:11434"
    s.ollama_model = "test-model"
    return s


class FakeOllamaClient:
    """Stands in for ollama.Client so tests never hit a real local model."""

    def __init__(self, response_content: str | None = None, raise_error: bool = False):
        self.response_content = response_content
        self.raise_error = raise_error
        self.last_call_kwargs = None

    def chat(self, **kwargs):
        self.last_call_kwargs = kwargs
        if self.raise_error:
            raise ConnectionError("could not connect to ollama")
        return {"message": {"content": self.response_content}}


@pytest.fixture
def fake_ollama_client():
    def _make(category="invoice", confidence=0.9, reasoning="Looks like an invoice."):
        content = json.dumps(
            {"category": category, "confidence": confidence, "reasoning": reasoning}
        )
        return FakeOllamaClient(response_content=content)

    return _make
