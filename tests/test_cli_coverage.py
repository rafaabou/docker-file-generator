"""In-process coverage for the Click CLI.

The rest of the suite calls the CLI through a subprocess, which is correct for
contract tests but invisible to coverage. These tests exercise every command
and flag in the same process so the CLI itself is measured.
"""

from __future__ import annotations

import json
import runpy
import sys
import tempfile
from pathlib import Path

import pytest
from click.testing import CliRunner

from docker_file_generator import __version__
from docker_file_generator import cli as cli_module
from docker_file_generator.cli import cli
from docker_file_generator.routing import LEGACY, Route


@pytest.fixture()
def runner() -> CliRunner:
    return CliRunner()


def write(root: Path, name: str, text: str) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def python_project(root: Path) -> None:
    write(root, "requirements.txt", "flask==3.0.3\n")
    write(root, "app.py", "from flask import Flask\napp = Flask(__name__)\n\n@app.route('/health')\ndef health():\n    return 'ok'\n")


def invoke(runner: CliRunner, *args: str, **kwargs: object):
    return runner.invoke(cli, [str(arg) for arg in args], **kwargs)


def test_group_help_and_version(runner: CliRunner) -> None:
    assert runner.invoke(cli, ["--help"]).exit_code == 0
    result = runner.invoke(cli, ["--version"])
    assert result.exit_code == 0
    assert __version__ in result.output


@pytest.mark.parametrize(
    ("flags", "expected"),
    [
        ((), 20),
        (("--no-dockerfile-2",), 0),
        (("--no-dockerfile-2", "--fast"), 0),
        (("--no-dockerfile-2", "--dry-run"), 0),
        (("--no-dockerfile-2", "--init"), 0),
        (("--no-dockerfile-2", "--validate-config"), 0),
        (("--no-dockerfile-2", "--print-config"), 0),
        (("--no-dockerfile-2", "--explain", "defaults.port"), 0),
        (("--no-dockerfile-2", "--no-config"), 0),
    ],
)
def test_generate_flags(runner: CliRunner, tmp_path: Path, flags: tuple[str, ...], expected: int) -> None:
    python_project(tmp_path)
    result = invoke(runner, "generate", tmp_path, *flags)
    assert result.exit_code == expected, result.output
    if expected == 0 and "--dry-run" not in flags:
        assert (tmp_path / "Dockerfile-1").is_file() or any(flag in flags for flag in ("--print-config", "--explain", "--validate-config"))


def test_generate_uses_custom_config_file(runner: CliRunner, tmp_path: Path) -> None:
    python_project(tmp_path)
    custom = tmp_path / "custom.yaml"
    write(custom.parent, custom.name, "defaults:\n  port: 9100\n")
    result = invoke(runner, "generate", tmp_path, "--no-dockerfile-2", "--fast", "--config", custom)
    assert result.exit_code == 0, result.output
    assert "PORT=9100" in result.output or "EXPOSE 9100" in result.output or "9100" in result.output


def test_generate_environment_escape_hatches(runner: CliRunner, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    python_project(tmp_path)
    monkeypatch.setenv("EXTRA_COPY", "COPY extra.txt .")
    monkeypatch.setenv("EXTRA_RUN", "RUN echo extra")
    monkeypatch.setenv("EXTRA_DIRECTIVES", "LABEL extra=true")
    result = invoke(runner, "generate", tmp_path, "--no-dockerfile-2", "--fast")
    assert result.exit_code == 0, result.output
    dockerfile = (tmp_path / "Dockerfile-1").read_text(encoding="utf-8")
    assert "COPY extra.txt ." in dockerfile
    assert "RUN echo extra" in dockerfile
    assert "LABEL extra=true" in dockerfile


def test_generate_unknown_explain_key(runner: CliRunner, tmp_path: Path) -> None:
    python_project(tmp_path)
    result = invoke(runner, "generate", tmp_path, "--explain", "does.not.exist")
    assert result.exit_code != 0
    assert "unknown option" in result.output


def test_generate_bad_config_is_a_click_error(runner: CliRunner, tmp_path: Path) -> None:
    python_project(tmp_path)
    write(tmp_path, "dockerfile.yaml", "unknown_key: 1\n")
    result = invoke(runner, "generate", tmp_path, "--no-dockerfile-2", "--fast")
    assert result.exit_code != 0
    assert "unknown_key" in result.output or "unknown" in result.output.lower()


def test_generate_falls_back_for_project_without_plugin(runner: CliRunner, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli_module, "route", lambda _root: Route(LEGACY, "unknown", "no migrated plugin matched this project"))
    result = invoke(runner, "generate", tmp_path, "--no-dockerfile-2", "--fast")
    assert result.exit_code == 20
    assert "using the Bash renderer" in result.output


def test_generate_fallback_when_plugin_does_not_claim(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    python_project(tmp_path)
    runner = CliRunner()
    monkeypatch.setattr(cli_module, "plugin_for", lambda _language: type("Plugin", (), {"detects": lambda self, _root: False})())
    result = invoke(runner, "generate", tmp_path, "--no-dockerfile-2", "--fast")
    assert result.exit_code == 20
    assert "does not claim" in result.output


def test_generate_fallback_when_no_plugin_registered(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    python_project(tmp_path)
    runner = CliRunner()
    monkeypatch.setattr(cli_module, "plugin_for", lambda _language: None)
    result = invoke(runner, "generate", tmp_path, "--no-dockerfile-2", "--fast")
    assert result.exit_code == 20
    assert "no plugin for" in result.output


@pytest.mark.parametrize("error", ["unsupported", "broken"])
def test_generate_plugin_failures_fall_back(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: str) -> None:
    python_project(tmp_path)
    runner = CliRunner()

    class Plugin:
        def detects(self, _root: Path) -> bool:
            return True

        def run(self, _request: object) -> None:
            if error == "unsupported":
                raise cli_module.Unsupported("not supported here")
            raise RuntimeError("bad plugin")

    monkeypatch.setattr(cli_module, "plugin_for", lambda _language: Plugin())
    result = invoke(runner, "generate", tmp_path, "--no-dockerfile-2", "--fast")
    assert result.exit_code == 20
    assert "Bash renderer" in result.output


def test_reference_command(runner: CliRunner, tmp_path: Path) -> None:
    stdout = invoke(runner, "reference")
    assert stdout.exit_code == 0
    assert "Configuration reference" in stdout.output
    target = tmp_path / "reference.md"
    result = invoke(runner, "reference", "--output", target)
    assert result.exit_code == 0
    assert "Generated from" in target.read_text(encoding="utf-8")


def test_route_command(runner: CliRunner, tmp_path: Path) -> None:
    python_project(tmp_path)
    assert "python" in invoke(runner, "route", tmp_path).output
    assert invoke(runner, "route").exit_code == 0


def test_validate_command(runner: CliRunner, tmp_path: Path) -> None:
    python_project(tmp_path)
    assert "configuration is valid" in invoke(runner, "validate", tmp_path).output
    assert json.loads(invoke(runner, "validate", tmp_path, "--print-config").output)
    assert "defaults.port" in invoke(runner, "validate", tmp_path, "--explain", "defaults.port").output
    write(tmp_path, "dockerfile.yaml", "bad: 1\n")
    assert invoke(runner, "validate", tmp_path).exit_code != 0
    assert invoke(runner, "validate", tmp_path, "--explain", "unknown.key").exit_code != 0


def test_init_command(runner: CliRunner, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    result = invoke(runner, "init", tmp_path)
    assert result.exit_code == 0
    assert "schema" in (tmp_path / "dockerfile.yaml").read_text(encoding="utf-8")
    assert invoke(runner, "init", tmp_path).exit_code != 0
    assert invoke(runner, "init", tmp_path, "--force").exit_code == 0
    with tempfile.TemporaryDirectory() as empty:
        monkeypatch.chdir(empty)
        assert invoke(runner, "init").exit_code == 0


def test_config_show_and_example(runner: CliRunner, tmp_path: Path) -> None:
    python_project(tmp_path)
    assert json.loads(invoke(runner, "config", "show", tmp_path).output)
    assert "defaults.port" in invoke(runner, "config", "show", tmp_path, "--explain", "defaults.port").output
    assert json.loads(invoke(runner, "config", "example", tmp_path).output)
    assert json.loads(invoke(runner, "config", "example", tmp_path, "--all-options").output)
    custom = tmp_path / "custom.yaml"
    write(custom.parent, custom.name, "defaults:\n  port: 9100\n")
    assert "9100" in invoke(runner, "config", "example", tmp_path, "--config", custom, "--all-options").output
    assert json.loads(invoke(runner, "config", "example", tmp_path, "--no-config").output)
    write(tmp_path, "dockerfile.yaml", "bad: 1\n")
    assert invoke(runner, "config", "show", tmp_path).exit_code != 0
    assert invoke(runner, "config", "example", tmp_path).exit_code != 0
    assert invoke(runner, "config", "explain", "defaults.port", tmp_path).exit_code != 0
    assert invoke(runner, "explain", "defaults.port", tmp_path).exit_code != 0


def test_explain_commands(runner: CliRunner, tmp_path: Path) -> None:
    python_project(tmp_path)
    assert "defaults.port" in invoke(runner, "config", "explain", "defaults.port", tmp_path).output
    assert "defaults.port" in invoke(runner, "explain", "defaults.port", tmp_path).output
    assert invoke(runner, "config", "explain", "unknown.key", tmp_path).exit_code != 0
    assert invoke(runner, "explain", "unknown.key", tmp_path).exit_code != 0


def test_generate_project_overrides_reach_request(runner: CliRunner, tmp_path: Path) -> None:
    python_project(tmp_path)
    write(tmp_path, "dockerfile.yaml", "images:\n  python: 'python:3.11-alpine'\nbacking_services:\n  postgres:\n    image: 'postgres:17-alpine'\n")
    result = invoke(runner, "generate", tmp_path, "--no-dockerfile-2", "--fast")
    assert result.exit_code == 0, result.output
    assert "python:3.11-alpine" in (tmp_path / "Dockerfile-1").read_text(encoding="utf-8")


def test_main_and_module_entrypoint(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "argv", ["docker-file-generator", "--version"])
    with pytest.raises(SystemExit) as exc:
        cli_module.main()
    assert exc.value.code == 0

    monkeypatch.setattr(sys, "argv", ["__main__.py", "--version"])
    with pytest.raises(SystemExit) as exc:
        runpy.run_module("docker_file_generator.__main__", run_name="__main__")
    assert exc.value.code == 0

    monkeypatch.setattr(sys, "argv", ["cli.py", "--version"])
    with pytest.raises(SystemExit) as exc:
        runpy.run_module("docker_file_generator.cli", run_name="__main__")
    assert exc.value.code == 0
