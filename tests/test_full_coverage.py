"""Branches reachable only through helpers or unusual-but-valid inputs."""

from __future__ import annotations

from pathlib import Path

from docker_file_generator import manifest, registry
from docker_file_generator.config import load_config
from docker_file_generator.render.python_dockerfile import render_python


def test_tagged_yaml_scalar_is_safe_loaded(tmp_path: Path) -> None:
    (tmp_path / "dockerfile.yaml").write_text("defaults:\n  port: !mytag 9000\n", encoding="utf-8")
    assert load_config(tmp_path, environ={}).get("defaults.port") == 9000


def test_redact_secret_named_key(monkeypatch) -> None:
    monkeypatch.setitem(manifest.OPTIONS_BY_KEY, "service.api_key", registry.OPTIONS[0])
    assert manifest.redact("service.api_key", "hunter2") == manifest.REDACTED


def test_python_render_keeps_detected_data_volume(tmp_path: Path) -> None:
    (tmp_path / "app.py").write_text("print('hello')\n", encoding="utf-8")
    (tmp_path / "requirements.txt").write_text("", encoding="utf-8")
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "seed.txt").write_text("seed\n", encoding="utf-8")
    rendered, facts = render_python(tmp_path)
    assert facts.volume_line == 'VOLUME ["/app/data"]'
    assert 'VOLUME ["/app/data"]' in rendered.dockerfile_1
