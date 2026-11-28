"""Documented commands must actually work (task 5.3).

Every command the README and USER-GUIDE tell a user to run is executed here, so
the docs cannot drift away from the CLI.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

README = (ROOT / "README.md").read_text(encoding="utf-8")
GUIDE = (ROOT / "USER-GUIDE.md").read_text(encoding="utf-8")


def cli(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "docker_file_generator", *args],
        cwd=str(cwd or ROOT),
        env={"PYTHONPATH": str(ROOT), "PATH": "/usr/bin:/bin", "HOME": str(ROOT)},
        capture_output=True,
        text=True,
        timeout=180,
    )


def wrapper(*args: str, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["bash", str(ROOT / "create-dockerfile.sh"), *args],
        cwd=str(cwd),
        env={"PATH": "/usr/bin:/bin", "HOME": str(cwd)},
        capture_output=True,
        text=True,
        timeout=600,
    )


@pytest.fixture
def python_project(tmp_path) -> Path:
    root = tmp_path / "svc"
    root.mkdir()
    (root / "requirements.txt").write_text("flask==3.0.3\ngunicorn==23.0.0\n", encoding="utf-8")
    (root / "main.py").write_text(
        "from flask import Flask\n\napp = Flask(__name__)\n\n\n@app.route('/health')\ndef h():\n    return 'ok'\n",
        encoding="utf-8",
    )
    return root


def test_docs_mention_every_cli_command():
    for command in ("generate", "validate", "init", "route", "reference", "explain", "config show", "config example"):
        assert command in README, command
        assert command in GUIDE, command


def test_readme_reports_current_skill_version():
    skill = (ROOT / "skills" / "dockerfile-generator" / "SKILL.md").read_text(encoding="utf-8")
    match = re.search(r'^\s+version: "([^"]+)"', skill, re.MULTILINE)
    assert match, "SKILL.md metadata.version is missing"
    assert f"v{match.group(1)}" in README, "README must report the current skill version"


def test_readme_route_example(python_project):
    result = cli("route", str(python_project))
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() in {"python", "legacy"}


def test_readme_generate_example(python_project):
    result = cli("generate", str(python_project), "--no-dockerfile-2", "--fast")
    assert result.returncode == 0, result.stderr
    assert (python_project / "Dockerfile-1").is_file()


def test_guide_validate_example(python_project):
    assert cli("validate", str(python_project)).returncode == 0


def test_guide_init_example(tmp_path):
    target = tmp_path / "fresh"
    target.mkdir()
    result = cli("init", str(target))
    assert result.returncode == 0, result.stderr
    assert (target / "dockerfile.yaml").is_file()
    assert cli("validate", str(target)).returncode == 0


def test_guide_config_show_example(python_project):
    result = cli("config", "show", str(python_project))
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["schema"]["version"] == 1
    assert any(entry["key"] == "defaults.port" for entry in payload["options"])


def test_guide_explain_example(python_project):
    result = cli("explain", "defaults.port", str(python_project))
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["key"] == "defaults.port"
    assert payload["affects"]


def test_guide_reference_example():
    result = cli("reference")
    assert result.returncode == 0, result.stderr
    assert "defaults.port" in result.stdout


def test_guide_config_example_command():
    result = cli("config", "example", ".")
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["schema"]["version"] == 1


def test_guide_yaml_config_workflow(python_project):
    (python_project / "dockerfile.yaml").write_text(
        "schema:\n  version: 1\n\ndefaults:\n  port: 9100\n  health: /ready\n\nimages:\n  python: python:3.12.4-alpine\n\nbacking_services:\n  postgres:\n    image: postgres:16-alpine\n",
        encoding="utf-8",
    )
    assert cli("validate", str(python_project)).returncode == 0
    result = cli("generate", str(python_project), "--no-dockerfile-2", "--fast")
    assert result.returncode == 0, result.stderr
    text = (python_project / "Dockerfile-1").read_text(encoding="utf-8")
    assert "EXPOSE 9100" in text
    assert "http://localhost:9100/ready" in text


def test_guide_strict_error_example(tmp_path):
    root = tmp_path / "bad"
    root.mkdir()
    (root / "dockerfile.yaml").write_text("defaults:\n  prot: 8080\n", encoding="utf-8")
    result = cli("validate", str(root))
    assert result.returncode != 0
    assert "unknown configuration key" in result.stderr
    assert "dockerfile.yaml:" in result.stderr


def test_guide_wrapper_fallback_for_compose(python_project):
    result = wrapper("--no-dockerfile-2", "--fast", "--compose", cwd=python_project)
    assert result.returncode == 0, result.stdout + result.stderr
    assert (python_project / "compose.yaml").is_file()


def test_guide_wrapper_init_example(tmp_path):
    root = tmp_path / "legacyinit"
    root.mkdir()
    (root / "requirements.txt").write_text("flask\n", encoding="utf-8")
    result = wrapper("--init", "--no-dockerfile-2", "--fast", cwd=root)
    assert result.returncode == 0, result.stdout + result.stderr
    assert (root / "dockerfile.conf").is_file()


def test_multi_stage_flag_is_documented_and_works(tmp_path):
    assert "--multi-stage" in README
    assert "--multi-stage" in GUIDE
    assert "--multi-stage" in cli("generate", "--help").stdout
    root = tmp_path / "genericms"
    root.mkdir()
    (root / "run.sh").write_text("#!/bin/sh\nexec ./app\n", encoding="utf-8")
    result = wrapper("--no-dockerfile-2", "--fast", "--multi-stage", cwd=root)
    assert result.returncode == 0, result.stdout + result.stderr
    text = (root / "Dockerfile-1").read_text(encoding="utf-8")
    assert " AS builder" in text
    assert " AS runtime" in text
    assert "COPY --from=builder /app /app" in text


def test_certify_non_default_config_is_documented():
    assert "CERTIFY_CONFIG" in README
    assert "CERTIFY_CONFIG" in GUIDE
    config = ROOT / "tests" / "bash" / "configs" / "non-default.yaml"
    assert config.is_file()