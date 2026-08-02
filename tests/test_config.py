from pathlib import Path

import pytest

from app.config import load_routing_config


class TestLoadRoutingConfig:
    def test_happy_path(self, tmp_path):
        yaml_content = """
categories:
  - name: invoice
    description: Bills and invoices
    destination: invoices
  - name: other
    description: Everything else
    destination: other
webhook_url: null
"""
        path = tmp_path / "rules.yaml"
        path.write_text(yaml_content)

        config = load_routing_config(path)

        assert len(config.categories) == 2
        assert config.category_names() == ["invoice", "other"]
        assert config.get("invoice").destination == "invoices"
        assert config.webhook_url is None

    def test_missing_file_raises(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            load_routing_config(tmp_path / "does_not_exist.yaml")

    def test_no_categories_raises(self, tmp_path):
        path = tmp_path / "rules.yaml"
        path.write_text("categories: []\n")
        with pytest.raises(ValueError):
            load_routing_config(path)

    def test_empty_file_raises(self, tmp_path):
        path = tmp_path / "rules.yaml"
        path.write_text("")
        with pytest.raises(ValueError):
            load_routing_config(path)

    def test_get_unknown_category_returns_none(self, tmp_path):
        path = tmp_path / "rules.yaml"
        path.write_text(
            "categories:\n  - name: invoice\n    description: x\n    destination: invoices\n"
        )
        config = load_routing_config(path)
        assert config.get("nonexistent") is None

    def test_webhook_url_is_read_when_present(self, tmp_path):
        path = tmp_path / "rules.yaml"
        path.write_text(
            "categories:\n  - name: invoice\n    description: x\n    destination: invoices\n"
            "webhook_url: https://example.com/hook\n"
        )
        config = load_routing_config(path)
        assert config.webhook_url == "https://example.com/hook"
