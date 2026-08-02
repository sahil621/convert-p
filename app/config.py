"""Loads settings from the environment and category/routing rules from YAML."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import yaml
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Category:
    name: str
    description: str
    destination: str


@dataclass(frozen=True)
class RoutingConfig:
    categories: list[Category]
    webhook_url: str | None

    def category_names(self) -> list[str]:
        return [c.name for c in self.categories]

    def get(self, name: str) -> Category | None:
        for c in self.categories:
            if c.name == name:
                return c
        return None


class Settings:
    def __init__(self) -> None:
        self.ollama_host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
        self.ollama_model = os.getenv("OLLAMA_MODEL", "llama3.2")
        self.routing_rules_path = Path(os.getenv("ROUTING_RULES_PATH", "routing_rules.yaml"))
        self.routed_files_root = Path(os.getenv("ROUTED_FILES_ROOT", "./routed"))
        self.audit_log_path = Path(os.getenv("AUDIT_LOG_PATH", "./routing_audit.jsonl"))


def load_routing_config(path: Path) -> RoutingConfig:
    if not path.exists():
        raise FileNotFoundError(
            f"Routing rules file not found at {path}. "
            "Copy routing_rules.yaml or set ROUTING_RULES_PATH."
        )

    with path.open("r", encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}

    raw_categories = raw.get("categories") or []
    if not raw_categories:
        raise ValueError(f"No categories defined in {path}")

    categories = [
        Category(
            name=c["name"],
            description=c.get("description", ""),
            destination=c["destination"],
        )
        for c in raw_categories
    ]

    return RoutingConfig(categories=categories, webhook_url=raw.get("webhook_url"))


settings = Settings()
