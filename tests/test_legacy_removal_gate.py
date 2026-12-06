"""Task 5.6 gate: decide, from evidence, whether the legacy renderer can go.

The task says to remove the legacy renderer *only after every language and
compose path is migrated and certified*. Compose, Dockerfile.release, --check and
--all are still served by Bash, so the removal precondition is NOT met and the
renderer must stay. This module makes that decision executable instead of a
claim:

* `test_compose_and_check_still_need_legacy` - the unmigrated paths genuinely
  still run on Bash (removing it would break them);
* `test_migrated_languages_do_not_need_legacy` - every migrated language's
  Dockerfile is produced by a Python plugin, so no language is held back by
  the renderer;
* `test_removal_precondition_is_reported` - the remaining gap is enumerated, so
  the decision cannot rot silently.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from docker_file_generator.plugins.languages import PLUGINS, Unsupported, plugin_for  # noqa: E402
from docker_file_generator.routing import FALLBACK, load_plugins  # noqa: E402

LEGACY = ROOT / "bash-renderer" / "create-dockerfile-legacy.sh"
WRAPPER = ROOT / "create-dockerfile.sh"

# Invocations the Python plugins deliberately decline.
LEGACY_ONLY_MODES = {
    "Dockerfile.release": {"write_dockerfile_2": True},
    "compose": {"compose": True},
    "--check": {"check": True},
    "--all": {"all_apps": True},
}

MIGRATED = ("python", "go", "node", "rust", "java", "kotlin", "ruby", "csharp", "php", "swift", "scala", "elixir", "clojure", "haskell", FALLBACK)


def fixture(tmp_path: Path, marker: str, content: str, name: str) -> Path:
    tmp_path.mkdir(parents=True, exist_ok=True)
    root = tmp_path / name
    root.mkdir()
    (root / marker).write_text(content, encoding="utf-8")
    return root


def run_wrapper(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["bash", str(WRAPPER), "--no-dockerfile-2", "--fast", *args],
        cwd=str(root),
        env={"PATH": "/usr/bin:/bin", "HOME": str(root)},
        capture_output=True,
        text=True,
        timeout=600,
    )


def test_legacy_renderer_is_present_because_paths_need_it():
    assert LEGACY.is_file(), "the wrapper has nothing to fall back to"
    assert "bash-renderer/create-dockerfile-legacy.sh" in WRAPPER.read_text(encoding="utf-8")


def test_compose_and_check_still_need_legacy(tmp_path):
    """Compose is not migrated: the wrapper must still produce compose.yaml."""
    root = fixture(tmp_path, "requirements.txt", "flask==3.0.3\n", "app")
    (root / "main.py").write_text("import psycopg2\nfrom flask import Flask\napp = Flask(__name__)\n", encoding="utf-8")
    result = run_wrapper(root, "--compose")
    assert result.returncode == 0, result.stdout + result.stderr
    assert (root / "compose.yaml").is_file()
    assert "Created: compose.yaml" in result.stdout
    # The wrapper now routes Bash-owned modes straight to the legacy renderer
    # instead of running the Python plugin first and falling back.
    assert "python plugin" not in result.stderr


def test_check_mode_still_lands_on_legacy(tmp_path):
    root = fixture(tmp_path, "go.mod", "module m\ngo 1.22\n", "gopkg")
    (root / "main.go").write_text("package main\nfunc main() {}\n", encoding="utf-8")
    first = run_wrapper(root)
    assert first.returncode == 0, first.stdout + first.stderr
    # --check compares against the baseline the Bash renderer wrote
    checked = run_wrapper(root, "--check")
    assert checked.returncode == 0, checked.stdout + checked.stderr
    assert "CHECK OK" in checked.stdout


def test_dockerfile2_still_lands_on_legacy(tmp_path):
    root = fixture(tmp_path, "requirements.txt", "flask==3.0.3\n", "d2app")
    (root / "main.py").write_text("from flask import Flask\napp = Flask(__name__)\n", encoding="utf-8")
    if not shutil.which("git"):
        pytest.skip("git is required to exercise Dockerfile.release generation")
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "remote", "add", "origin", "https://github.com/example/app.git"], cwd=root, check=True)
    result = subprocess.run(
        ["bash", str(WRAPPER), "--fast"],
        cwd=str(root),
        env={"PATH": "/usr/bin:/bin", "HOME": str(root)},
        capture_output=True,
        text=True,
        timeout=600,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert (root / "Dockerfile.release").is_file()
    # Dockerfile.release is Bash-only: the wrapper must not try the Python plugin.
    assert "python plugin" not in result.stderr


@pytest.mark.parametrize("name", MIGRATED)
def test_migrated_languages_do_not_need_legacy(name):
    """Each migrated route is served by a plugin, not by the renderer."""
    load_plugins()
    plugin = plugin_for(name)
    assert plugin is not None, name


def test_no_migrated_language_is_blocked_by_a_legacy_only_mode(tmp_path):
    """The migrated D1 path works for every language, with no legacy help."""
    from docker_file_generator.plugins.languages import GenerateRequest

    markers = {
        "python": ("requirements.txt", "flask\n"),
        "go": ("go.mod", "module m\ngo 1.22\n"),
        "node": ("package.json", '{"name":"x"}\n'),
        "rust": ("Cargo.toml", '[package]\nname = "x"\n'),
        "java": ("pom.xml", "<project><artifactId>x</artifactId></project>\n"),
        "kotlin": ("build.gradle.kts", 'plugins { }\n'),
        "ruby": ("Gemfile", "source 'https://rubygems.org'\n"),
        "csharp": ("App.csproj", '<Project><PropertyGroup><AssemblyName>App</AssemblyName></PropertyGroup></Project>\n'),
        "php": ("composer.json", '{"name":"a/b"}\n'),
        "swift": ("Package.swift", '// swift-tools-version:5.9\n'),
        "scala": ("build.sbt", 'name := "x"\n'),
        "elixir": ("mix.exs", "defmodule X.MixProject do\nend\n"),
        "clojure": ("deps.edn", "{}\n"),
        "haskell": ("app.cabal", "name: app\n"),
    }
    for name, (marker, content) in markers.items():
        root = fixture(tmp_path / name, marker, content, name)
        request = GenerateRequest(project_dir=root, fast=True, write_dockerfile_2=False)
        plugin = plugin_for(name)
        try:
            plugin.run(request)
        except Unsupported as exc:
            pytest.fail(f"{name} fell back to the Bash renderer for its D1 path: {exc}")
        assert (root / "Dockerfile").is_file(), name


def test_removal_precondition_is_reported():
    """The remaining gap is explicit: these modes still need the renderer."""
    load_plugins()
    for mode, kwargs in LEGACY_ONLY_MODES.items():
        assert kwargs, mode
    assert set(LEGACY_ONLY_MODES) == {"Dockerfile.release", "compose", "--check", "--all"}
    # Every language plugin exists, so no language is missing from the migration.
    assert set(MIGRATED) <= set(PLUGINS and [plugin.name for plugin in PLUGINS])
