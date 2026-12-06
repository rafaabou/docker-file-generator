"""Byte-parity gate: Python renderer vs the Bash renderer for Dockerfile.

The Bash output is the reference until the Python route is switched on, so
every fixture must match byte for byte - blank lines, shell substitutions and
Docker build variables included.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from docker_file_generator.detection.python_lang import detect_python
from docker_file_generator.outputs import stamp
from docker_file_generator.render.python_dockerfile import RenderOptions, build_dockerfile_1

LEGACY = Path(__file__).resolve().parent.parent / "bash-renderer" / "create-dockerfile-legacy.sh"
assert LEGACY.is_file(), f"legacy renderer missing: {LEGACY}"

from test_python_detection_parity import FIXTURES, run_legacy, write  # noqa: E402


def render_python(root: Path, **option_kwargs) -> str:
    facts = detect_python(root)
    options = RenderOptions(
        app_title=root.name,
        image_tag=root.name,
        image_source="local",
        vcs_ref="unknown",
        **option_kwargs,
    )
    return stamp(build_dockerfile_1(facts, options, root).dockerfile_1)


def diff(first: str, second: str) -> str:
    import difflib

    return "\n".join(difflib.unified_diff(first.splitlines(), second.splitlines(), "bash", "python", lineterm=""))


@pytest.mark.parametrize("name", sorted(FIXTURES))
def test_python_renderer_matches_legacy(tmp_path, name):
    files = FIXTURES[name]
    root = tmp_path / name
    root.mkdir()
    for relative, text in files.items():
        write(root, relative, text)

    python = render_python(root)
    run_legacy(root)
    bash = (root / "Dockerfile").read_text(encoding="utf-8")
    assert python == bash, diff(bash, python)


def test_renderer_matches_legacy_with_escape_hatches(tmp_path):
    root = tmp_path / "escape-hatches"
    root.mkdir()
    write(root, "requirements.txt", "fastapi==0.115.0\n")
    write(root, "main.py", "from fastapi import FastAPI\n\napp = FastAPI(__name__)\n")
    write(root, "main.py", "from fastapi import FastAPI\n\napp = FastAPI(__name__)\n\n\n@app.route('/health')\ndef h():\n    return 'ok'\n")

    python = render_python(root)
    run_legacy(root)
    bash = (root / "Dockerfile").read_text(encoding="utf-8")
    assert python == bash, diff(bash, python)


def test_renderer_matches_legacy_with_env_names(tmp_path):
    root = tmp_path / "env-names"
    root.mkdir()
    write(root, "requirements.txt", "fastapi==0.115.0\nuvicorn==0.32.0\n")
    write(
        root,
        "main.py",
        "import os\n\nfrom fastapi import FastAPI\n\napp = FastAPI(__name__)\nDATABASE_URL = os.getenv('DATABASE_URL', 'postgres://localhost:5432/app')\nAPI_TOKEN = os.environ['API_TOKEN']\nDEBUG = os.environ.get('DEBUG', '0')\n",
    )

    python = render_python(root)
    run_legacy(root)
    bash = (root / "Dockerfile").read_text(encoding="utf-8")
    assert python == bash, diff(bash, python)
    for text in (python, bash):
        assert "# docker run --rm \\" in text
        assert "#   env-names:1" in text
        assert "env-names:1 -p" not in text


def test_renderer_matches_legacy_with_pipconf_secret(tmp_path):
    root = tmp_path / "pipconf"
    root.mkdir()
    write(root, "requirements.txt", "flask==3.0.3\ngunicorn==23.0.0\n")
    write(root, "main.py", "from flask import Flask\n\napp = Flask(__name__)\n")
    write(root, "pip.conf", "[global]\nindex-url = https://user:pass@private.example.com/simple\n")

    python = render_python(root)
    run_legacy(root)
    bash = (root / "Dockerfile").read_text(encoding="utf-8")
    assert python == bash, diff(bash, python)


def test_renderer_matches_legacy_djangoignore(tmp_path):
    root = tmp_path / "ignore"
    root.mkdir()
    write(root, "requirements.txt", "flask==3.0.3\n")
    write(root, "main.py", "from flask import Flask\n\napp = Flask(__name__)\n")
    write(root, ".pypirc", "[pypi]\nrepository = https://user:pass@private.example.com\n")

    facts = detect_python(root)
    python = stamp(build_dockerfile_1(facts, RenderOptions(app_title="ignore"), root).dockerignore_1)
    run_legacy(root)
    bash = (root / ".dockerignore").read_text(encoding="utf-8")
    assert python == bash, diff(bash, python)


def test_renderer_matches_legacy_with_env_overrides(tmp_path):
    root = tmp_path / "overrides"
    root.mkdir()
    write(root, "requirements.txt", "flask==3.0.3\n")
    write(root, "main.py", "from flask import Flask\n\napp = Flask(__name__)\n")

    environment = {"PORT": "9100", "HEALTH": "/ready", "PATH": "/usr/bin:/bin", "HOME": "/root"}
    facts = detect_python(root)
    options = RenderOptions(port="9100", health="/ready", app_title="overrides", image_tag="overrides")
    python = stamp(build_dockerfile_1(facts, options, root).dockerfile_1)

    result = subprocess.run(
        ["bash", str(LEGACY), "--no-dockerfile-2", "--fast"],
        cwd=root,
        env={**environment, "PATH": "/usr/bin:/bin", "HOME": "/root"},
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    bash = (root / "Dockerfile").read_text(encoding="utf-8")

    assert "EXPOSE 9100" in python and "http://localhost:9100/ready" in python
    assert python == bash, diff(bash, python)
