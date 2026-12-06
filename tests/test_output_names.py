"""Output names, generated-file marker and collision protection.

New runs write Dockerfile/.dockerignore; Dockerfile-1/.dockerignore-1 remain
available behind --legacy-names for one release. A file the tool did not
generate is never overwritten silently.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from click.testing import CliRunner

from docker_file_generator.cli import cli
from docker_file_generator.outputs import GENERATED_MARKER

ROOT = Path(__file__).resolve().parent.parent
LEGACY = ROOT / "bash-renderer" / "create-dockerfile-legacy.sh"


def project(root: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    (root / "requirements.txt").write_text("flask==3.0.3\n", encoding="utf-8")
    (root / "app.py").write_text("from flask import Flask\napp = Flask(__name__)\n", encoding="utf-8")


def python_run(root: Path, *args: str):
    return CliRunner().invoke(cli, ["generate", str(root), "--no-dockerfile-2", "--fast", *args])


def bash_run(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["bash", str(LEGACY), "--no-dockerfile-2", "--fast", *args],
        cwd=root,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=300,
    )


def test_python_writes_new_names_with_marker(tmp_path: Path) -> None:
    project(tmp_path)
    result = python_run(tmp_path)
    assert result.exit_code == 0, result.output
    assert (tmp_path / "Dockerfile").read_text(encoding="utf-8").startswith(GENERATED_MARKER + "\n")
    assert (tmp_path / ".dockerignore").read_text(encoding="utf-8").startswith(GENERATED_MARKER + "\n")
    assert not (tmp_path / "Dockerfile-1").exists()
    assert not (tmp_path / ".dockerignore-1").exists()


def test_python_legacy_names_are_deprecated_aliases(tmp_path: Path) -> None:
    project(tmp_path)
    result = python_run(tmp_path, "--legacy-names")
    assert result.exit_code == 0, result.output
    assert (tmp_path / "Dockerfile-1").read_text(encoding="utf-8") == (tmp_path / "Dockerfile").read_text(encoding="utf-8")
    assert (tmp_path / ".dockerignore-1").read_text(encoding="utf-8") == (tmp_path / ".dockerignore").read_text(encoding="utf-8")
    assert "Deprecated alias: Dockerfile-1" in result.output


def test_python_refuses_collision_and_force_backs_up(tmp_path: Path) -> None:
    project(tmp_path)
    (tmp_path / "Dockerfile").write_text("user file\n", encoding="utf-8")
    refused = python_run(tmp_path)
    assert refused.exit_code != 0
    assert "already exists and was not generated" in refused.output
    assert (tmp_path / "Dockerfile").read_text(encoding="utf-8") == "user file\n"
    forced = python_run(tmp_path, "--force")
    assert forced.exit_code == 0, forced.output
    assert (tmp_path / "Dockerfile.pre-dfg").read_text(encoding="utf-8") == "user file\n"
    assert (tmp_path / "Dockerfile").read_text(encoding="utf-8").startswith(GENERATED_MARKER + "\n")


def test_bash_refuses_collision_and_force_backs_up(tmp_path: Path) -> None:
    project(tmp_path)
    (tmp_path / "Dockerfile").write_text("user file\n", encoding="utf-8")
    refused = bash_run(tmp_path)
    assert refused.returncode != 0
    assert "already exists and was not generated" in refused.stderr
    assert (tmp_path / "Dockerfile").read_text(encoding="utf-8") == "user file\n"
    forced = bash_run(tmp_path, "--force", "--legacy-names")
    assert forced.returncode == 0, forced.stdout + forced.stderr
    assert (tmp_path / "Dockerfile.pre-dfg").read_text(encoding="utf-8") == "user file\n"
    assert (tmp_path / "Dockerfile").read_text(encoding="utf-8").startswith(GENERATED_MARKER + "\n")
    assert (tmp_path / "Dockerfile-1").read_text(encoding="utf-8") == (tmp_path / "Dockerfile").read_text(encoding="utf-8")


def test_dry_run_never_touches_a_user_file(tmp_path: Path) -> None:
    project(tmp_path)
    (tmp_path / "Dockerfile").write_text("user file\n", encoding="utf-8")
    assert python_run(tmp_path, "--dry-run").exit_code == 0
    assert (tmp_path / "Dockerfile").read_text(encoding="utf-8") == "user file\n"
    assert not (tmp_path / "Dockerfile.pre-dfg").exists()
