"""The generated docs must stay in step with the registry (task 5.2)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from docker_file_generator.docs import reference_markdown, resolved_example, sample_keys, starter_yaml  # noqa: E402
from docker_file_generator.registry import OPTIONS  # noqa: E402


def cli(*args: str) -> str:
    result = subprocess.run(
        [sys.executable, "-m", "docker_file_generator", *args],
        cwd=ROOT,
        env={"PYTHONPATH": str(ROOT), "PATH": "/usr/bin:/bin"},
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout


def test_reference_documents_every_option():
    text = reference_markdown()
    for item in OPTIONS:
        assert f"`{item.key}`" in text, item.key
        assert item.description in text, item.key
        for section in item.affects:
            assert section in text, (item.key, section)


def test_reference_documents_environment_names():
    text = reference_markdown()
    for item in OPTIONS:
        if item.env:
            assert f"`{item.env}`" in text, item.env


def test_checked_in_reference_matches_the_generator():
    on_disk = (ROOT / "docs" / "CONFIGURATION.md").read_text(encoding="utf-8")
    assert on_disk == reference_markdown(), "run: python3 -m docker_file_generator reference --output docs/CONFIGURATION.md"


def test_checked_in_global_defaults_match_the_registry():
    from docker_file_generator.registry import render_defaults_yaml

    on_disk = (ROOT / "config" / "defaults.yaml").read_text(encoding="utf-8")
    assert on_disk == render_defaults_yaml(), "regenerate config/defaults.yaml from render_defaults_yaml()"


def test_resolved_example_is_valid_and_complete():
    from docker_file_generator.config import load_config

    config = load_config(ROOT, environ={})
    payload = json.loads(resolved_example(config, sample_keys()))
    assert payload["schema"]["version"] == 1
    keys = [entry["key"] for entry in payload["options"]]
    assert len(keys) == len(set(keys))
    sections = {key.split(".")[0] for key in keys}
    assert {"defaults", "images", "backing_services"} <= sections
    for entry in payload["options"]:
        for field in ("value", "source", "condition", "explanation", "affects", "result"):
            assert field in entry, (entry["key"], field)


def test_checked_in_resolved_example_matches_the_generator():
    from docker_file_generator.config import load_config

    config = load_config(ROOT, environ={})
    on_disk = (ROOT / "docs" / "RESOLVED-EXAMPLE.json").read_text(encoding="utf-8")
    assert on_disk == resolved_example(config, sample_keys(), portable=True), "run: python3 -m docker_file_generator config example . > docs/RESOLVED-EXAMPLE.json"


def test_starter_yaml_validates():
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "dockerfile.yaml").write_text(starter_yaml(), encoding="utf-8")
        result = subprocess.run(
            [sys.executable, "-m", "docker_file_generator", "validate", str(root)],
            cwd=ROOT,
            env={"PYTHONPATH": str(ROOT), "PATH": "/usr/bin:/bin"},
            capture_output=True,
            text=True,
            timeout=120,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        assert "configuration is valid" in result.stdout


def test_cli_reference_and_example_commands_run():
    assert "Configuration reference" in cli("reference")
    assert json.loads(cli("config", "example", "."))["schema"]["version"] == 1