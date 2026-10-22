"""End-to-end CLI parity for every target language.

The router can report a language plugin long before the CLI used to ask the
Python-only plugin. These fixtures prove the CLI now selects the plugin the
router chose, and that Dockerfile-1 / .dockerignore-1 stay byte-identical to
the Bash renderer for all 15 targets.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
LEGACY = ROOT / "legacy" / "create-dockerfile-legacy.sh"
pytestmark = pytest.mark.skipif(not LEGACY.is_file(), reason="legacy renderer not available")

FIXTURES: dict[str, dict[str, str]] = {
    "python": {
        "requirements.txt": "fastapi==0.110\nuvicorn==0.29\n",
        "main.py": "from fastapi import FastAPI\napp = FastAPI()\n",
    },
    "go": {
        "go.mod": "module example.com/myapp\n\ngo 1.22\n",
        "main.go": "package main\nfunc main() {}\n",
    },
    "node": {
        "package.json": '{"name":"myapp","main":"index.js"}\n',
        "index.js": "console.log(1)\n",
    },
    "rust": {
        "Cargo.toml": '[package]\nname = "hello"\nversion = "0.1.0"\n',
        "src/main.rs": "fn main() {}\n",
    },
    "java": {"pom.xml": "<project><artifactId>demo</artifactId></project>\n"},
    "kotlin": {
        "build.gradle.kts": 'plugins { kotlin("jvm") }\ndependencies { implementation("io.ktor:ktor-server-core:2.3.0") }\n',
    },
    "ruby": {
        "Gemfile": "source 'https://rubygems.org'\ngem 'sinatra'\n",
        "app.rb": "puts 1\n",
    },
    "csharp": {
        "WebApp.csproj": '<Project Sdk="Microsoft.NET.Sdk.Web"><PropertyGroup><AssemblyName>WebApp</AssemblyName></PropertyGroup></Project>\n',
    },
    "php": {"composer.json": '{"require":{"laravel/framework":"^11.0"}}\n'},
    "swift": {
        "Package.swift": "// swift-tools-version:5.9\nimport PackageDescription\nlet package = Package(name: \"MyApp\", targets: [.executableTarget(name: \"MyApp\")])\n",
    },
    "scala": {"build.sbt": 'name := "demo"\nenablePlugins(PlayScala)\n'},
    "elixir": {
        "mix.exs": "defmodule Demo.MixProject do\n use Mix.Project\n def project, do: [app: :demo, version: \"0.1.0\"]\nend\n",
    },
    "clojure": {"project.clj": '(defproject demo "0.1.0" :dependencies [[org.clojure/clojure "1.11.1"]])\n'},
    "haskell": {
        "myapp.cabal": "cabal-version: 3.0\nname: myapp\nexecutable myapp\n main-is: Main.hs\n",
    },
    "spa": {
        "package.json": '{"name":"va","scripts":{"build":"vite build"},"devDependencies":{"vite":"^5.0.0"}}\n',
        "index.html": '<div id="app"></div>\n',
        "vite.config.js": "export default {}\n",
        "main.js": "console.log(import.meta.env.VITE_X)\n",
    },
}


def write_fixture(root: Path, files: dict[str, str]) -> None:
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def run_legacy(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", str(LEGACY), "--no-dockerfile-2", "--fast", *args],
        cwd=root,
        env={"PATH": "/usr/bin:/bin", "HOME": str(root)},
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=300,
    )


def run_cli(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "docker_file_generator", "generate", "--no-dockerfile-2", "--fast", *args],
        cwd=root,
        env={"PYTHONPATH": str(ROOT), "PATH": "/usr/bin:/bin", "HOME": str(root)},
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=300,
    )


def run_wrapper(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", str(ROOT / "create-dockerfile.sh"), *args],
        cwd=root,
        env={"PATH": "/usr/bin:/bin", "HOME": str(root)},
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=300,
    )


@pytest.mark.parametrize("language", sorted(FIXTURES))
def test_cli_matches_legacy_for_every_language(tmp_path: Path, language: str):
    files = FIXTURES[language]
    # Both copies keep the same basename: the renderer derives OCI labels and
    # the cheat-sheet image tag from the project directory name.
    cli_root = tmp_path / "cli" / "app"
    legacy_root = tmp_path / "legacy" / "app"
    cli_root.mkdir(parents=True)
    legacy_root.mkdir(parents=True)
    write_fixture(cli_root, files)
    write_fixture(legacy_root, files)

    legacy = run_legacy(legacy_root)
    assert legacy.returncode == 0, legacy.stdout + legacy.stderr
    cli = run_cli(cli_root)
    assert cli.returncode == 0, cli.stdout + cli.stderr

    for name in ("Dockerfile-1", ".dockerignore-1"):
        assert (cli_root / name).read_text(encoding="utf-8") == (legacy_root / name).read_text(encoding="utf-8"), (language, name)
    assert cli.stdout == legacy.stdout
    assert cli.stderr == legacy.stderr


@pytest.mark.parametrize("language", sorted(FIXTURES))
def test_cli_init_matches_legacy_for_every_language(tmp_path: Path, language: str):
    files = FIXTURES[language]
    cli_root = tmp_path / "cli" / "app"
    legacy_root = tmp_path / "legacy" / "app"
    cli_root.mkdir(parents=True)
    legacy_root.mkdir(parents=True)
    write_fixture(cli_root, files)
    write_fixture(legacy_root, files)

    legacy = run_legacy(legacy_root, "--init")
    assert legacy.returncode == 0, legacy.stdout + legacy.stderr
    cli = run_cli(cli_root, "--init")
    assert cli.returncode == 0, cli.stdout + cli.stderr

    for name in ("Dockerfile-1", ".dockerignore-1", "dockerfile.conf"):
        assert (cli_root / name).read_text(encoding="utf-8") == (legacy_root / name).read_text(encoding="utf-8"), (language, name)
    assert cli.stdout == legacy.stdout
    assert cli.stderr == legacy.stderr


def test_init_dry_run_writes_nothing_and_matches_console(tmp_path: Path):
    files = FIXTURES["python"]
    cli_root = tmp_path / "cli" / "app"
    legacy_root = tmp_path / "legacy" / "app"
    cli_root.mkdir(parents=True)
    legacy_root.mkdir(parents=True)
    write_fixture(cli_root, files)
    write_fixture(legacy_root, files)

    legacy = run_legacy(legacy_root, "--init", "--dry-run")
    assert legacy.returncode == 0, legacy.stdout + legacy.stderr
    cli = run_cli(cli_root, "--init", "--dry-run")
    assert cli.returncode == 0, cli.stdout + cli.stderr

    for root in (cli_root, legacy_root):
        for name in ("Dockerfile-1", ".dockerignore-1", "dockerfile.conf"):
            assert not (root / name).exists(), (root, name)
    assert cli.stdout == legacy.stdout
    assert cli.stderr == legacy.stderr


def test_wrapper_resolves_relative_target_and_config(tmp_path: Path):
    project = tmp_path / "app"
    project.mkdir()
    write_fixture(project, FIXTURES["go"])
    (tmp_path / "custom.yaml").write_text("defaults:\n  port: 9191\n", encoding="utf-8")

    result = subprocess.run(
        ["bash", str(ROOT / "create-dockerfile.sh"), "--config", "custom.yaml", "app", "--no-dockerfile-2", "--fast"],
        cwd=tmp_path,
        env={"PATH": "/usr/bin:/bin", "HOME": str(tmp_path)},
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "EXPOSE 9191" in (project / "Dockerfile-1").read_text(encoding="utf-8")


def test_default_wrapper_skips_python_for_dockerfile_2(tmp_path: Path):
    """The default run owns Dockerfile-2, so it must go straight to Bash.

    Before the routing fix every default run printed a Python fallback INFO
    line before the Bash renderer produced the same result.
    """
    root = tmp_path / "app"
    root.mkdir()
    write_fixture(root, FIXTURES["python"])
    if not shutil.which("git"):
        pytest.skip("git is required to exercise Dockerfile-2 generation")
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "remote", "add", "origin", "https://github.com/example/app.git"], cwd=root, check=True)

    result = run_wrapper(root)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "[INFO]" not in result.stdout + result.stderr
    assert (root / "Dockerfile-1").is_file()
    assert (root / "Dockerfile-2").is_file()
