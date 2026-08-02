import io

import pytest
from fastapi.testclient import TestClient

import app.main as main_module
from app.classifier import ClassifierError
from app.models import ClassificationResult


@pytest.fixture
def client(routing_config, settings, monkeypatch):
    monkeypatch.setattr(main_module, "get_settings", lambda: settings)
    monkeypatch.setattr(main_module, "get_routing_config", lambda: routing_config)
    return TestClient(main_module.app)


def _upload(client, filename="doc.txt", content=b"some document content"):
    return io.BytesIO(content), filename


class TestHealth:
    def test_health_ok(self, client):
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok"}


class TestCategories:
    def test_lists_configured_categories(self, client, routing_config):
        resp = client.get("/categories")
        assert resp.status_code == 200
        names = [c["name"] for c in resp.json()]
        assert names == routing_config.category_names()


class TestClassifyEndpoint:
    def test_happy_path(self, client, monkeypatch):
        fake_result = ClassificationResult(category="invoice", confidence=0.9, reasoning="Has a total due")
        monkeypatch.setattr(main_module, "classify_text", lambda *a, **k: fake_result)

        file_bytes, filename = _upload(client)
        resp = client.post("/documents/classify", files={"file": (filename, file_bytes, "text/plain")})

        assert resp.status_code == 200
        body = resp.json()
        assert body["category"] == "invoice"
        assert body["confidence"] == 0.9

    def test_unsupported_file_type_returns_415(self, client):
        file_bytes = io.BytesIO(b"binary data")
        resp = client.post("/documents/classify", files={"file": ("doc.xyz", file_bytes, "application/octet-stream")})
        assert resp.status_code == 415

    def test_empty_file_returns_400(self, client):
        file_bytes = io.BytesIO(b"")
        resp = client.post("/documents/classify", files={"file": ("doc.txt", file_bytes, "text/plain")})
        assert resp.status_code == 400

    def test_whitespace_only_file_returns_422(self, client):
        file_bytes = io.BytesIO(b"   \n  ")
        resp = client.post("/documents/classify", files={"file": ("doc.txt", file_bytes, "text/plain")})
        assert resp.status_code == 422

    def test_classifier_error_returns_502(self, client, monkeypatch):
        def raise_classifier_error(*a, **k):
            raise ClassifierError("model unreachable")

        monkeypatch.setattr(main_module, "classify_text", raise_classifier_error)

        file_bytes, filename = _upload(client)
        resp = client.post("/documents/classify", files={"file": (filename, file_bytes, "text/plain")})
        assert resp.status_code == 502


class TestRouteEndpoint:
    def test_happy_path_moves_file(self, client, monkeypatch, settings):
        fake_result = ClassificationResult(category="resume", confidence=0.8, reasoning="CV-shaped")
        monkeypatch.setattr(main_module, "classify_text", lambda *a, **k: fake_result)

        file_bytes, filename = _upload(client, filename="cv.txt", content=b"Jordan Lee, Software Engineer")
        resp = client.post("/documents/route", files={"file": (filename, file_bytes, "text/plain")})

        assert resp.status_code == 200
        body = resp.json()
        assert body["classification"]["category"] == "resume"
        assert body["moved"] is True

        dest = settings.routed_files_root / "resumes" / "cv.txt"
        assert dest.exists()
        assert dest.read_bytes() == b"Jordan Lee, Software Engineer"

    def test_unsupported_file_type_returns_415(self, client):
        file_bytes = io.BytesIO(b"binary data")
        resp = client.post("/documents/route", files={"file": ("doc.xyz", file_bytes, "application/octet-stream")})
        assert resp.status_code == 415

    def test_classifier_error_returns_502_and_does_not_route(self, client, monkeypatch, settings):
        def raise_classifier_error(*a, **k):
            raise ClassifierError("model unreachable")

        monkeypatch.setattr(main_module, "classify_text", raise_classifier_error)

        file_bytes, filename = _upload(client, filename="cv.txt")
        resp = client.post("/documents/route", files={"file": (filename, file_bytes, "text/plain")})

        assert resp.status_code == 502
        # nothing should have been written since classification failed first
        assert not settings.routed_files_root.exists()

    def test_webhook_notified_when_configured(self, client, monkeypatch, routing_config, settings):
        fake_result = ClassificationResult(category="invoice", confidence=0.9, reasoning="x")
        monkeypatch.setattr(main_module, "classify_text", lambda *a, **k: fake_result)

        object.__setattr__(routing_config, "webhook_url", "https://example.com/hook")

        called = {}

        def fake_notify(url, result, client=None):
            called["url"] = url
            called["result"] = result
            return True

        monkeypatch.setattr(main_module, "notify_webhook", fake_notify)

        file_bytes, filename = _upload(client)
        resp = client.post("/documents/route", files={"file": (filename, file_bytes, "text/plain")})

        assert resp.status_code == 200
        assert called["url"] == "https://example.com/hook"
