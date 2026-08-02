"""Takes a classification result and acts on it: moves the file into its
destination folder, appends an audit log entry, and optionally notifies
a webhook.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from app.config import RoutingConfig, Settings
from app.models import ClassificationResult, RoutingResult


class UnknownCategoryError(Exception):
    pass


def resolve_destination(category: str, config: RoutingConfig, root: Path) -> Path:
    cat = config.get(category)
    if cat is None:
        raise UnknownCategoryError(f"No routing rule for category '{category}'")
    return root / cat.destination


def route_file(
    filename: str,
    content: bytes,
    classification: ClassificationResult,
    config: RoutingConfig,
    settings: Settings,
) -> RoutingResult:
    destination_dir = resolve_destination(classification.category, config, settings.routed_files_root)
    destination_dir.mkdir(parents=True, exist_ok=True)

    destination_path = _unique_path(destination_dir / filename)
    destination_path.write_bytes(content)

    _append_audit_log(settings.audit_log_path, filename, classification, str(destination_path))

    return RoutingResult(
        filename=filename,
        classification=classification,
        destination_path=str(destination_path),
        moved=True,
    )


def _unique_path(path: Path) -> Path:
    """Avoid clobbering an existing file with the same name by appending
    a counter, e.g. invoice.pdf -> invoice (1).pdf."""
    if not path.exists():
        return path
    stem, suffix, parent = path.stem, path.suffix, path.parent
    counter = 1
    candidate = parent / f"{stem} ({counter}){suffix}"
    while candidate.exists():
        counter += 1
        candidate = parent / f"{stem} ({counter}){suffix}"
    return candidate


def _append_audit_log(
    log_path: Path,
    filename: str,
    classification: ClassificationResult,
    destination_path: str,
) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "timestamp": time.time(),
        "filename": filename,
        "category": classification.category,
        "confidence": classification.confidence,
        "reasoning": classification.reasoning,
        "destination_path": destination_path,
    }
    with log_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")


def notify_webhook(url: str, result: RoutingResult, client=None) -> bool:
    """POST the routing result to a webhook. Returns True on success,
    False on failure (never raises — a webhook failure shouldn't break
    routing, which already succeeded)."""
    if client is None:
        import httpx

        client = httpx.Client(timeout=5.0)

    try:
        response = client.post(url, json=result.model_dump())
        return response.status_code < 400
    except Exception:
        return False
