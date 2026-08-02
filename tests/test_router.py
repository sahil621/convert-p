import json

import pytest

from app.models import ClassificationResult
from app.router import UnknownCategoryError, notify_webhook, resolve_destination, route_file


class FakeHttpClient:
    def __init__(self, status_code=200, raise_error=False):
        self.status_code = status_code
        self.raise_error = raise_error
        self.last_post = None

    def post(self, url, json=None):
        self.last_post = (url, json)
        if self.raise_error:
            raise ConnectionError("webhook host unreachable")

        class Resp:
            def __init__(self, code):
                self.status_code = code

        return Resp(self.status_code)


class TestResolveDestination:
    def test_happy_path(self, routing_config, tmp_path):
        dest = resolve_destination("invoice", routing_config, tmp_path)
        assert dest == tmp_path / "invoices"

    def test_unknown_category_raises(self, routing_config, tmp_path):
        with pytest.raises(UnknownCategoryError):
            resolve_destination("not_a_category", routing_config, tmp_path)


class TestRouteFile:
    def test_happy_path_moves_file_and_writes_content(self, routing_config, settings):
        classification = ClassificationResult(category="invoice", confidence=0.9, reasoning="Invoice-like")
        result = route_file("bill.txt", b"invoice content", classification, routing_config, settings)

        assert result.moved is True
        assert result.filename == "bill.txt"
        dest = settings.routed_files_root / "invoices" / "bill.txt"
        assert dest.exists()
        assert dest.read_bytes() == b"invoice content"

    def test_creates_destination_directory_if_missing(self, routing_config, settings):
        assert not (settings.routed_files_root / "invoices").exists()
        classification = ClassificationResult(category="invoice", confidence=0.9, reasoning="x")
        route_file("bill.txt", b"data", classification, routing_config, settings)
        assert (settings.routed_files_root / "invoices").exists()

    def test_duplicate_filename_gets_unique_name(self, routing_config, settings):
        classification = ClassificationResult(category="invoice", confidence=0.9, reasoning="x")
        first = route_file("bill.txt", b"first", classification, routing_config, settings)
        second = route_file("bill.txt", b"second", classification, routing_config, settings)

        assert first.destination_path != second.destination_path
        assert first.filename == second.filename == "bill.txt"
        # both files preserved with their own content
        from pathlib import Path

        assert Path(first.destination_path).read_bytes() == b"first"
        assert Path(second.destination_path).read_bytes() == b"second"

    def test_unknown_category_raises(self, routing_config, settings):
        classification = ClassificationResult(category="not_real", confidence=0.9, reasoning="x")
        with pytest.raises(UnknownCategoryError):
            route_file("bill.txt", b"data", classification, routing_config, settings)

    def test_appends_audit_log_entry(self, routing_config, settings):
        classification = ClassificationResult(category="resume", confidence=0.75, reasoning="CV format")
        route_file("cv.txt", b"resume content", classification, routing_config, settings)

        assert settings.audit_log_path.exists()
        lines = settings.audit_log_path.read_text().strip().splitlines()
        assert len(lines) == 1
        entry = json.loads(lines[0])
        assert entry["filename"] == "cv.txt"
        assert entry["category"] == "resume"
        assert entry["confidence"] == 0.75

    def test_multiple_routes_append_multiple_log_lines(self, routing_config, settings):
        classification = ClassificationResult(category="invoice", confidence=0.9, reasoning="x")
        route_file("a.txt", b"1", classification, routing_config, settings)
        route_file("b.txt", b"2", classification, routing_config, settings)

        lines = settings.audit_log_path.read_text().strip().splitlines()
        assert len(lines) == 2


class TestNotifyWebhook:
    def test_happy_path_returns_true_on_2xx(self, routing_config, settings):
        classification = ClassificationResult(category="invoice", confidence=0.9, reasoning="x")
        result = route_file("bill.txt", b"data", classification, routing_config, settings)

        client = FakeHttpClient(status_code=200)
        success = notify_webhook("https://example.com/hook", result, client=client)

        assert success is True
        assert client.last_post[0] == "https://example.com/hook"

    def test_returns_false_on_4xx_5xx(self, routing_config, settings):
        classification = ClassificationResult(category="invoice", confidence=0.9, reasoning="x")
        result = route_file("bill.txt", b"data", classification, routing_config, settings)

        client = FakeHttpClient(status_code=500)
        assert notify_webhook("https://example.com/hook", result, client=client) is False

    def test_returns_false_on_connection_error_without_raising(self, routing_config, settings):
        classification = ClassificationResult(category="invoice", confidence=0.9, reasoning="x")
        result = route_file("bill.txt", b"data", classification, routing_config, settings)

        client = FakeHttpClient(raise_error=True)
        # should not raise, even though the underlying client does
        assert notify_webhook("https://example.com/hook", result, client=client) is False
