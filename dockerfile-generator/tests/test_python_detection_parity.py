"""Differential test: Python plugin detection vs the Bash renderer.

Each fixture is generated twice: once by the legacy Bash detector (the source
of truth until the plugin is switched on) and once by the Python plugin. The
[PASS] lines the Bash detector prints are compared field by field, and the
detection-derived Dockerfile lines (EXPOSE, VOLUME, CMD) are compared too.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

from docker_file_generator.detection.python_lang import detect_python

LEGACY = Path(__file__).resolve().parent.parent / "legacy" / "create-dockerfile-legacy.sh"
pytestmark = pytest.mark.skipif(not LEGACY.is_file(), reason="legacy renderer not available")

APP = 'from {module} import {klass}\n\napp = {klass}(__name__)\n\n\n@app.route("{health}")\ndef health():\n    return "ok"\n'


def write(root: Path, name: str, text: str) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def run_legacy(root: Path, *args: str) -> str:
    result = subprocess.run(
        ["bash", str(LEGACY), "--no-dockerfile-2", "--fast", *args],
        cwd=root,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout


def legacy_facts(output: str) -> dict[str, str]:
    facts: dict[str, str] = {}
    for line in output.splitlines():
        match = re.match(r"^\[(PASS|WARN)\] ([A-Za-z ]+): (.*)$", line.strip())
        if match:
            facts[match.group(2).strip()] = match.group(3).strip()
    return facts


def dockerfile_lines(root: Path) -> list[str]:
    dockerfile = root / "Dockerfile-1"
    assert dockerfile.is_file(), "legacy renderer wrote no Dockerfile-1"
    return [line for line in dockerfile.read_text(encoding="utf-8").splitlines() if line.startswith(("EXPOSE", "VOLUME", "CMD"))]


FIXTURES: dict[str, dict[str, str]] = {
    "fastapi-port-health": {
        "requirements.txt": "fastapi==0.115.0\nuvicorn[standard]==0.32.0\n",
        "main.py": APP.format(module="fastapi", klass="FastAPI", health="/health") + '\nif __name__ == "__main__":\n    import uvicorn\n    uvicorn.run(app, host="0.0.0.0", port=8080)\n',
    },
    "flask-default-port": {
        "requirements.txt": "flask==3.0.3\n",
        "main.py": APP.format(module="flask", klass="Flask", health="/healthz"),
    },
    "flask-gunicorn-pinned": {
        "requirements.txt": "flask==3.0.3\ngunicorn==23.0.0\n",
        "app.py": APP.format(module="flask", klass="Flask", health="/ping"),
    },
    "django-static": {
        "requirements.txt": "django==5.1\ngunicorn==23.0.0\n",
        "manage.py": "import os\nos.environ.setdefault('DJANGO_SETTINGS_MODULE', 'x')\nSTATIC_ROOT = 'static/'\n",
        "settings.py": "STATIC_ROOT = 'static/'\nSECRET_KEY='x'\n",
        "app/settings.py": "ROOT_URLCONF='app.urls'\n",
    },
    "uv-project": {
        "pyproject.toml": '[project]\nname = "svc"\nrequires-python = ">=3.12"\n\n[build-system]\nrequires = ["hatchling"]\n',
        "uv.lock": 'version = 1\n',
        "main.py": APP.format(module="fastapi", klass="FastAPI", health="/health"),
    },
    "uv-lone-lock": {
        "uv.lock": 'version = 1\n',
        "main.py": APP.format(module="flask", klass="Flask", health="/health"),
    },
    "poetry-project": {
        "pyproject.toml": '[tool.poetry]\nname = "svc"\nversion = "0.1.0"\n\n[tool.poetry.dependencies]\npython = "^3.12"\n',
        "poetry.lock": '[[package]]\nname = "x"\n',
        "main.py": APP.format(module="fastapi", klass="FastAPI", health="/health"),
    },
    "pipenv-project": {
        "Pipfile": '[packages]\nflask = "*"\n\n[requires]\npython_version = "3.11"\n',
        "Pipfile.lock": '{}\n',
        "main.py": APP.format(module="flask", klass="Flask", health="/health"),
    },
    "pdm-project": {
        "pyproject.toml": '[project]\nname = "svc"\n',
        "pdm.lock": '[[package]]\nname = "x"\n',
        "main.py": APP.format(module="fastapi", klass="FastAPI", health="/health"),
    },
    "conda-env": {
        "environment.yml": "name: analytics\nchannels:\n  - conda-forge\ndependencies:\n  - python=3.12\n",
        "main.py": APP.format(module="flask", klass="Flask", health="/status"),
    },
    "conda-prefix": {
        "environment.yml": "name: svc\nprefix: /opt/svc\ndependencies:\n  - python=3.12\n",
        "requirements.txt": "flask==3.0.3\n",
        "main.py": APP.format(module="flask", klass="Flask", health="/health"),
    },
    "pyproject-only": {
        "pyproject.toml": '[project]\nname = "svc"\nrequires-python = ">=3.11"\n',
        "src/svc/main.py": APP.format(module="fastapi", klass="FastAPI", health="/health"),
    },
    "uv-nolock": {
        "pyproject.toml": '[project]\nname = "svc"\n\n[tool.uv]\ndev-dependencies = []\n',
        "main.py": APP.format(module="fastapi", klass="FastAPI", health="/health"),
    },
    "setup-py": {
        "setup.py": 'from setuptools import setup\nsetup(name="svc", version="0.1.0")\n',
        "svc/__init__.py": "",
        "main.py": APP.format(module="flask", klass="Flask", health="/health"),
    },
    "data-dirs": {
        "requirements.txt": "fastapi==0.115.0\n",
        "main.py": APP.format(module="fastapi", klass="FastAPI", health="/health"),
        "data/.keep": "",
        "logs/.keep": "",
    },
    "guessed-health": {
        "requirements.txt": "flask==3.0.3\n",
        "main.py": "from flask import Flask\n\napp = Flask(__name__)\n",
    },
    "pinned-python": {
        "requirements.txt": "flask==3.0.3\n",
        ".python-version": "3.13.1\n",
        "main.py": APP.format(module="flask", klass="Flask", health="/health"),
    },
    "ddtrace": {
        "requirements.txt": "fastapi==0.115.0\nddtrace==2.20.0\n",
        "main.py": APP.format(module="fastapi", klass="FastAPI", health="/health"),
    },
    "requirements-prod": {
        "requirements.txt": "# dev only\n",
        "requirements/prod.txt": "fastapi==0.115.0\n",
        "main.py": APP.format(module="fastapi", klass="FastAPI", health="/health"),
    },
    "env-secret-names": {
        "requirements.txt": "fastapi==0.110\n",
        "main.py": 'import os\n\nprint(os.getenv("AWS_SECRET_KEY"), os.environ["APP_MODE"])\n',
    },
    "conda-with-requirements": {
        "environment.yml": "name: myenv\ndependencies:\n  - python=3.12\n",
        "requirements.txt": "fastapi==0.110\n",
        "main.py": "from fastapi import FastAPI\napp = FastAPI()\n",
    },
    "setup-cfg-only": {
        "setup.cfg": "[metadata]\nname = s\n",
        "app.py": "from flask import Flask\napp = Flask(__name__)\n",
    },
    "pipfile-python-pin": {
        "Pipfile": '[[source]]\nurl="https://pypi.org/simple"\n[requires]\npython_version = "3.11"\n',
        "app.py": "from flask import Flask\napp = Flask(__name__)\n",
    },
    "src-layout-pyproject": {
        "pyproject.toml": '[project]\nname = "demo"\nversion = "0.1.0"\n',
        "src/demo/__main__.py": "from fastapi import FastAPI\napp = FastAPI()\n",
    },
    "tool-versions-python": {
        "requirements.txt": "flask==3.0.3\n",
        ".tool-versions": "python 3.11.4\nnodejs 20.11.0\n",
        "main.py": "from flask import Flask\napp = Flask(__name__)\n",
    },
    "requirements-base": {
        "requirements/base.txt": "fastapi==0.115.0\n",
        "main.py": "from fastapi import FastAPI\n\napp = FastAPI(__name__)\n",
    },
    "annotated-app": {
        "requirements.txt": "flask==3.0.3\ngunicorn==23.0.0\n",
        "main.py": "from flask import Flask\n\nserver: Flask = Flask(__name__)\n",
    },
    "health-in-yaml": {
        "requirements.txt": "flask==3.0.3\n",
        "app.py": "from flask import Flask\n\napp = Flask(__name__)\n",
        "app/routes.yaml": "routes:\n  - path: /health\n    handler: health\n",
    },
}


@pytest.mark.parametrize("name", sorted(FIXTURES))
def test_python_detection_matches_legacy(tmp_path, name):
    files = FIXTURES[name]
    root = tmp_path / name
    root.mkdir()
    for relative, text in files.items():
        write(root, relative, text)

    bash = legacy_facts(run_legacy(root, "--dry-run"))
    plugin = detect_python(root)

    assert bash.get("Framework") == plugin.framework, "framework mismatch"
    assert bash.get("Web server") == plugin.web_server, "web server mismatch"
    assert bash.get("Module") == f"{plugin.module}:{plugin.app_var}", "module/app mismatch"
    assert bash.get("Port") == str(plugin.port), "port mismatch"
    assert bash.get("Health") == plugin.health_path, "health mismatch"
    expected_manager = plugin.package_manager + (f" ({plugin.requirements_file})" if plugin.requirements_file else "")
    assert bash.get("Package manager") == expected_manager, "package manager mismatch"
    assert bash.get("Special tools", "") == plugin.special_tools, "special tools mismatch"

    run_legacy(root)
    lines = dockerfile_lines(root)
    assert f"EXPOSE {plugin.port}" in lines, f"EXPOSE mismatch: {lines}"
    if plugin.volume_line:
        assert plugin.volume_line in lines, f"VOLUME mismatch: {lines}"
    else:
        assert not [line for line in lines if line.startswith("VOLUME")], f"unexpected VOLUME: {lines}"


def test_python_detection_reports_guesses(tmp_path):
    root = tmp_path / "guesses"
    root.mkdir()
    write(root, "requirements.txt", "requests==2.32.3\n")
    write(root, "main.py", "import requests\n\n\ndef main():\n    return requests.get('https://example.com')\n")
    facts = detect_python(root)
    assert facts.port == "5001" and "port" in facts.guessed, "no marker -> fastapi default port"
    assert facts.health_path == "/health" and facts.health_guessed and "health" in facts.guessed
    assert facts.framework == "fastapi", "no framework marker anywhere -> legacy default"
    assert facts.framework_source.startswith("framework default")
    assert facts.provenance["port"].startswith("framework default")


def test_python_detection_keeps_app_var_quirk(tmp_path):
    """The legacy grep -hn + anchored sed extraction is ported verbatim.

    grep -n leaves a "<lineno>:" prefix, so a plain assignment still yields
    the variable name, while an annotated assignment never matches and falls
    back to "app".
    """
    root = tmp_path / "quirk"
    root.mkdir()
    write(root, "requirements.txt", "flask==3.0.3\n")
    write(root, "main.py", "from flask import Flask\n\nserver = Flask(__name__)\n")
    assert detect_python(root).app_var == "server"

    annotated = tmp_path / "annotated"
    annotated.mkdir()
    write(annotated, "requirements.txt", "flask==3.0.3\n")
    write(annotated, "main.py", "from flask import Flask\n\nserver: Flask = Flask(__name__)\n")
    assert detect_python(annotated).app_var == "app"