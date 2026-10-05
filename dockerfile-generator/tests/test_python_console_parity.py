"""Console parity: the Python plugin must print what the Bash renderer prints.

The harness greps stdout for [PASS]/[WARN] lines, so switching renderers must
not change a single console line.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from docker_file_generator.plugins.python import GenerateRequest, PythonPlugin
from docker_file_generator.render import console

LEGACY = Path(__file__).resolve().parent.parent / "legacy" / "create-dockerfile-legacy.sh"
pytestmark = pytest.mark.skipif(not LEGACY.is_file(), reason="legacy renderer not available")

from test_python_detection_parity import FIXTURES, write  # noqa: E402

APP = "from fastapi import FastAPI\n\napp = FastAPI(__name__)\n\n\n@app.route('/health')\ndef h():\n    return 'ok'\n"


def legacy_console(root: Path, env: dict[str, str] | None = None) -> str:
    result = subprocess.run(
        ["bash", str(LEGACY), "--no-dockerfile-2", "--fast"],
        cwd=root,
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout


def plugin_console(root: Path, **kwargs) -> str:
    request = GenerateRequest(project_dir=root, fast=True, write_dockerfile_2=False, **kwargs)
    plugin = PythonPlugin()
    result = plugin.run(request)
    del result
    return "\n".join(request.emit) + "\n"


def first_difference(first: str, second: str) -> str:
    import difflib

    return "\n".join(difflib.unified_diff(first.splitlines(), second.splitlines(), "bash", "python", lineterm="", n=1))


@pytest.mark.parametrize("name", sorted(FIXTURES))
def test_console_matches_legacy(tmp_path, name):
    root = tmp_path / name
    root.mkdir()
    for relative, text in FIXTURES[name].items():
        write(root, relative, text)

    bash = legacy_console(root)
    for generated in ("Dockerfile-1", ".dockerignore-1", ".dockerignore"):
        (root / generated).unlink(missing_ok=True)
    python = plugin_console(root)
    assert python == bash, first_difference(bash, python)


def test_console_matches_legacy_with_env_names(tmp_path):
    root = tmp_path / "console-env"
    root.mkdir()
    write(root, "requirements.txt", "fastapi==0.115.0\nuvicorn==0.32.0\n")
    write(root, "main.py", "import os\n\nfrom fastapi import FastAPI\n\napp = FastAPI(__name__)\nMODE = os.getenv('APP_MODE')\nTOKEN = os.environ['API_TOKEN']\n")

    bash = legacy_console(root)
    for generated in ("Dockerfile-1", ".dockerignore-1", ".dockerignore"):
        (root / generated).unlink(missing_ok=True)
    python = plugin_console(root)
    assert python == bash, first_difference(bash, python)


def test_console_matches_legacy_with_overrides(tmp_path):
    root = tmp_path / "console-overrides"
    root.mkdir()
    write(root, "requirements.txt", "flask==3.0.3\ngunicorn==23.0.0\n")
    write(root, "main.py", "from flask import Flask\n\napp = Flask(__name__)\n")
    env = {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path), "PORT": "9100", "HEALTH": "/ready"}

    bash = legacy_console(root, env=env)
    for generated in ("Dockerfile-1", ".dockerignore-1", ".dockerignore"):
        (root / generated).unlink(missing_ok=True)
    python = plugin_console(root, port="9100", health="/ready")
    assert python == bash, first_difference(bash, python)


def test_console_matches_legacy_with_dockerignore_backup(tmp_path):
    root = tmp_path / "console-ignore"
    root.mkdir()
    write(root, "requirements.txt", "flask==3.0.3\ngunicorn==23.0.0\n")
    write(root, "main.py", "from flask import Flask\n\napp = Flask(__name__)\n")
    write(root, ".dockerignore", "node_modules\n")

    bash = legacy_console(root)
    assert "Backed up your .dockerignore to .dockerignore.bak" in bash
    generated = (root / "Dockerfile-1").read_text(encoding="utf-8")
    ignore = (root / ".dockerignore").read_text(encoding="utf-8")
    # Restore the pristine project so the plugin sees the same starting state.
    for path in ("Dockerfile-1", ".dockerignore-1", ".dockerignore", ".dockerignore.bak"):
        (root / path).unlink(missing_ok=True)
    write(root, ".dockerignore", "node_modules\n")
    python = plugin_console(root)
    assert python == bash, first_difference(bash, python)
    assert (root / "Dockerfile-1").read_text(encoding="utf-8") == generated
    assert (root / ".dockerignore").read_text(encoding="utf-8") == ignore
    assert (root / ".dockerignore.bak").read_text(encoding="utf-8") == "node_modules\n"


def test_plugin_refuses_unsupported_modes(tmp_path):
    root = tmp_path / "unsupported"
    root.mkdir()
    write(root, "requirements.txt", "flask==3.0.3\n")
    write(root, "main.py", "from flask import Flask\n\napp = Flask(__name__)\n")
    plugin = PythonPlugin()
    assert plugin.detects(root)
    for kwargs in ({"write_dockerfile_2": True}, {"compose": True}, {"check": True}, {"all_apps": True}):
        request = GenerateRequest(project_dir=root, **{"fast": True, "write_dockerfile_2": False, **kwargs})
        with pytest.raises(Exception) as excinfo:
            plugin.run(request)
        assert "Bash renderer" in str(excinfo.value)


def test_plugin_dry_run_writes_nothing(tmp_path):
    root = tmp_path / "dry"
    root.mkdir()
    write(root, "requirements.txt", "flask==3.0.3\ngunicorn==23.0.0\n")
    write(root, "main.py", "from flask import Flask\n\napp = Flask(__name__)\n")
    plugin_console(root, dry_run=True)
    assert not (root / "Dockerfile-1").exists()
    assert not (root / ".dockerignore-1").exists()
    assert not (root / ".dockerignore").exists()