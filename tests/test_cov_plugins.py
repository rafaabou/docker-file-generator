"""Coverage tests for the multi-language plugin host (plugins/languages.py).

Every plugin class gets a run() over a tmp_path fixture plus module-level helper
coverage, so the Docker-2-era console branches (image overrides, notes, init,
fallback) stay exercised end to end.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from docker_file_generator.plugins.languages import (
    PLUGINS,
    GenerateRequest,
    Unsupported,
    _apply_guesses,
    _JVMPluginBase,
    apply_image_overrides,
    begin,
    header_lines,
    jvm_grace_note,
    plugin_for,
    register_all,
    write_init,
)


def write(root: Path, name: str, text: str) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def make_request(root: Path, **kwargs: object) -> GenerateRequest:
    params: dict[str, object] = {"project_dir": root, "fast": True, "write_dockerfile_2": False}
    params.update(kwargs)
    return GenerateRequest(**params)  # type: ignore[arg-type]


def console(request: GenerateRequest) -> str:
    return "\n".join(request.emit)


# --------------------------------------------------------------------- module


def test_plugin_for_returns_each_plugin_instance() -> None:
    for plugin in PLUGINS:
        assert plugin_for(plugin.name) is not None, plugin.name


def test_plugin_for_unknown_language_returns_none() -> None:
    assert plugin_for("does-not-exist") is None


def test_register_all_registers_every_plugin() -> None:
    class _Registry:
        def __init__(self) -> None:
            self.registered: list[object] = []

        def register(self, plugin: object) -> None:
            self.registered.append(plugin)

    registry = _Registry()
    register_all(registry)  # type: ignore[arg-type]
    assert len(registry.registered) == len(PLUGINS)  # type: ignore[attr-defined]


@pytest.mark.parametrize("flag", ["write_dockerfile_2", "compose", "check", "all_apps"])
def test_refuse_unsupported_modes(tmp_path: Path, flag: str) -> None:
    overrides: dict[str, object] = {flag: True}
    if flag != "write_dockerfile_2":
        overrides["write_dockerfile_2"] = False
    request = GenerateRequest(project_dir=tmp_path, fast=True, **overrides)  # type: ignore[arg-type]
    with pytest.raises(Unsupported):
        begin(request, [], "python")


def test_apply_image_overrides_replaces_known_fields_only() -> None:
    class _Facts:
        image: str = "python:3.12.4-alpine"

    facts = _Facts()
    apply_image_overrides("python", facts, {"images.python": "python:3.13-alpine", "images.unknown": "x"})  # type: ignore[arg-type]
    assert facts.image == "python:3.13-alpine"  # type: ignore[attr-defined]


def test_header_lines_fast_and_dry_run(tmp_path: Path) -> None:
    emit: list[str] = []
    request = GenerateRequest(project_dir=tmp_path, fast=False, write_dockerfile_2=False, dry_run=True)
    header_lines(emit, request)
    assert "(dry-run: files will be removed after preview)" in emit
    assert "--- Host Tools ---" in emit


def test_write_init_manager_note_and_write(tmp_path: Path) -> None:
    lines = write_init(tmp_path, "python", "pip", "5001", "/health", False)
    assert lines == ["Wrote dockerfile.conf - edit values and re-run to apply."]
    assert "Detected: language=python manager=pip" in (tmp_path / "dockerfile.conf").read_text(encoding="utf-8")


def test_write_init_dry_run_writes_nothing(tmp_path: Path) -> None:
    lines = write_init(tmp_path, "python", "pip", "5001", "/health", True)
    assert lines == ["Wrote dockerfile.conf - edit values and re-run to apply."]
    assert not (tmp_path / "dockerfile.conf").exists()


def test_begin_generic_emits_unknown_language_warning(tmp_path: Path) -> None:
    emit: list[str] = []
    begin(GenerateRequest(project_dir=tmp_path, fast=True, write_dockerfile_2=False), emit, "generic")
    assert "[WARN] Language not detected - using generic fallback." in emit


def test_apply_guesses_drops_request_overrides() -> None:
    request = GenerateRequest(project_dir=Path("/tmp"), port="8080", health="/health")
    assert _apply_guesses(["port", "health", "entrypoint"], request) == ["entrypoint"]


def test_jvm_grace_note_matrix() -> None:
    for language in ("java", "kotlin", "scala", "clojure"):
        assert jvm_grace_note(language) == "[PASS] Health grace: 60s (JVM)"
    for language in ("elixir", "swift", "haskell", "rust", "python", "go", "generic"):
        assert jvm_grace_note(language) is None


def test_jvm_plugin_base_helpers() -> None:
    base = _JVMPluginBase()
    with pytest.raises(NotImplementedError):
        base.detects(Path("/tmp"))
    emit: list[str] = []
    base._emit_version_notes(emit, None)  # type: ignore[arg-type]
    assert emit == []


# --------------------------------------------------------------------- python


def test_python_plugin_full_flow(tmp_path: Path) -> None:
    write(tmp_path, "requirements.txt", "flask==3.0.3\n")
    write(tmp_path, "uv.lock", "{}\n")
    write(tmp_path, "pyproject.toml", '[project]\nname = "demo"\nrequires-python = ">=3.12"\n[tool.uv]\n')
    write(tmp_path, "pip.conf", "[global]\nindex-url = https://p.example.com/simple\n")
    write(tmp_path, "main.py", 'import os\n\nos.environ["APP_FOO"]\n')

    request = make_request(
        tmp_path,
        port="5001",
        health="/healthz",
        stopsignal="SIGTERM",
        extra_copy="COPY extra.txt ./",
        extra_run="RUN echo extra",
        extra_directives="LABEL demo=true",
        images={"images.python": "python:3.13-alpine"},
        init=True,
        dry_run=False,
    )
    result = plugin_for("python").run(request)  # type: ignore[union-attr]

    out = console(request)
    assert "[PASS] Python image: python:3.13-alpine (from version file)" in out
    assert "[PASS] Overrides applied: PORT=5001 HEALTH=/healthz" in out
    assert "[PASS] Private registry: pip.conf via BuildKit secret (not in image)" in out
    assert "[PASS] Extra lines inserted before USER" in out
    assert "[PASS] Stopsignal inserted before ENTRYPOINT" in out
    assert "[PASS] Extra directives inserted before ENTRYPOINT" in out
    assert "[PASS] Env passthrough inserted after WORKDIR (all stages)" in out
    assert "[WARN]" in out and "ignores pip.conf" in out
    assert (tmp_path / "Dockerfile-1").is_file()
    assert (tmp_path / ".dockerignore-1").is_file()
    assert (tmp_path / ".dockerignore").is_file()
    assert (tmp_path / "dockerfile.conf").is_file()
    assert result is not None


def test_python_plugin_detects_and_default_flow(tmp_path: Path) -> None:
    write(tmp_path, "requirements.txt", "flask==3.0.3\n")
    write(tmp_path, "main.py", 'from flask import Flask\n\napp = Flask(__name__)\n')
    plugin = plugin_for("python")
    assert plugin is not None
    assert plugin.detects(tmp_path) is True

    request = make_request(tmp_path)
    result = plugin.run(request)  # type: ignore[union-attr]

    out = console(request)
    assert "[WARN] Client shape: no port/health detected - HEALTHCHECK + default VOLUME + drawer setup omitted (PORT=/HEALTH= forces server shape)" in out
    assert (tmp_path / "Dockerfile-1").is_file()
    assert result is not None


# ----------------------------------------------------------------------- go


def test_go_plugin_full_flow(tmp_path: Path) -> None:
    write(tmp_path, "go.mod", "module example.com/demo\n\ngo 1.22\n")
    write(tmp_path, "main.go", 'package main\n\nimport "os"\n\nfunc main() { _ = os.Getenv("APP_FOO") }\n')
    write(tmp_path, "settings.xml", "<settings/>\n")

    request = make_request(tmp_path, port="8080", init=True, stopsignal="SIGTERM", extra_copy="COPY extra.go ./", extra_directives="LABEL go=true")
    result = plugin_for("go").run(request)  # type: ignore[union-attr]

    out = console(request)
    assert "[PASS] Overrides applied: PORT=8080 HEALTH=/health" in out
    assert "[PASS] Private registry: settings.xml via BuildKit secret (not in image)" in out
    assert "[PASS] Extra lines inserted before USER" in out
    assert "[PASS] Stopsignal inserted before ENTRYPOINT" in out
    assert "[PASS] Extra directives inserted before ENTRYPOINT" in out
    assert "[PASS] Env passthrough inserted after WORKDIR (all stages)" in out
    assert "[PASS] OCI labels:" in out
    assert (tmp_path / "Dockerfile-1").is_file()
    assert (tmp_path / "dockerfile.conf").is_file()
    assert result is not None


def test_go_plugin_detects_and_default_flow(tmp_path: Path) -> None:
    write(tmp_path, "go.mod", "module example.com/demo\n\ngo 1.22\n")
    write(tmp_path, "main.go", "package main\n\nfunc main() {}\n")
    plugin = plugin_for("go")
    assert plugin is not None
    assert plugin.detects(tmp_path) is True

    request = make_request(tmp_path)
    result = plugin.run(request)  # type: ignore[union-attr]

    out = console(request)
    assert "[WARN] Client shape: no port/health detected - HEALTHCHECK + default VOLUME + drawer setup omitted (PORT=/HEALTH= forces server shape)" in out
    assert (tmp_path / "Dockerfile-1").is_file()
    assert result is not None


# --------------------------------------------------------------------- java


def test_java_plugin_full_flow(tmp_path: Path) -> None:
    write(tmp_path, "pom.xml", '<project><artifactId>demo</artifactId></project>\n')
    write(tmp_path, ".java-version", "17\n")
    write(tmp_path, "gradle/wrapper/gradle-wrapper.properties", "distributionUrl=https://services.gradle.org/distributions/gradle-8.9-bin.zip\n")
    write(tmp_path, "settings.xml", "<settings/>\n")
    write(tmp_path, "src/main/java/demo/App.java", 'package demo;\n\npublic class App { public static String get() { return System.getenv("APP_MODE"); } }\n')

    request = make_request(tmp_path, port="8080", init=True, images={"images.java_major": "17", "images.gradle": "gradle:8.10-jdk21"})
    result = plugin_for("java").run(request)  # type: ignore[union-attr]

    out = console(request)
    assert "[PASS] Java major: 17 (from .java-version)" in out
    assert "[PASS] Gradle: 8.9 (from wrapper properties)" in out
    assert "[PASS] Health grace: 60s (JVM)" in out
    assert "[PASS] Overrides applied: PORT=8080 HEALTH=/health" in out
    assert "[PASS] Private registry: settings.xml via BuildKit secret (not in image)" in out
    assert "[PASS] Env passthrough inserted after WORKDIR (all stages)" in out
    assert (tmp_path / "Dockerfile-1").is_file()
    assert (tmp_path / "dockerfile.conf").is_file()
    assert result is not None


def test_java_plugin_detects_and_default_flow(tmp_path: Path) -> None:
    write(tmp_path, "pom.xml", '<project><artifactId>demo</artifactId></project>\n')
    write(tmp_path, "src/main/java/demo/App.java", 'package demo;\n\npublic class App { public static String get() { return System.getenv("APP_MODE"); } }\n')
    plugin = plugin_for("java")
    assert plugin is not None
    assert plugin.detects(tmp_path) is True

    request = make_request(tmp_path)
    result = plugin.run(request)  # type: ignore[union-attr]

    out = console(request)
    assert "[WARN] Client shape: no port/health detected - HEALTHCHECK + default VOLUME + drawer setup omitted (PORT=/HEALTH= forces server shape)" in out
    assert (tmp_path / "Dockerfile-1").is_file()
    assert result is not None


# --------------------------------------------------------------------- ruby


def test_ruby_plugin_full_flow(tmp_path: Path) -> None:
    write(tmp_path, "Gemfile", "source 'https://rubygems.org'\ngem 'rails', '~> 7.0'\n")
    write(tmp_path, "Gemfile.lock", "BUNDLED WITH\n    ruby 3.2.2\n")
    write(tmp_path, "config.ru", "run lambda { |env| }\n")

    request = make_request(tmp_path, port="3000", init=True, images={"images.ruby": "ruby:3.3-alpine"})
    result = plugin_for("ruby").run(request)  # type: ignore[union-attr]

    out = console(request)
    assert "[PASS] Ruby image: ruby:3.3-alpine (from version file)" in out
    assert "[PASS] Overrides applied: PORT=3000 HEALTH=/health" in out
    assert (tmp_path / "Dockerfile-1").is_file()
    assert (tmp_path / "dockerfile.conf").is_file()
    assert result is not None


def test_ruby_plugin_detects_and_default_flow(tmp_path: Path) -> None:
    write(tmp_path, "Gemfile", "source 'https://rubygems.org'\ngem 'rails', '~> 7.0'\n")
    write(tmp_path, "config.ru", "run lambda { |env| }\n")
    plugin = plugin_for("ruby")
    assert plugin is not None
    assert plugin.detects(tmp_path) is True

    request = make_request(tmp_path)
    result = plugin.run(request)  # type: ignore[union-attr]

    out = console(request)
    assert "[WARN] Client shape: no port/health detected - HEALTHCHECK + default VOLUME + drawer setup omitted (PORT=/HEALTH= forces server shape)" in out
    assert (tmp_path / "Dockerfile-1").is_file()
    assert result is not None


# -------------------------------------------------------------------- csharp


def test_csharp_plugin_full_flow(tmp_path: Path) -> None:
    write(tmp_path, "App.csproj", '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><AssemblyName>App</AssemblyName></PropertyGroup></Project>\n')

    request = make_request(tmp_path, port="5000", init=True, images={"images.dotnet_major": "9"})
    result = plugin_for("csharp").run(request)  # type: ignore[union-attr]

    out = console(request)
    assert "[PASS] .NET major: 9 (from global.json)" in out
    assert "[PASS] Overrides applied: PORT=5000 HEALTH=/health" in out
    assert (tmp_path / "Dockerfile-1").is_file()
    assert (tmp_path / "dockerfile.conf").is_file()
    assert result is not None


def test_csharp_plugin_detects_and_default_flow(tmp_path: Path) -> None:
    write(tmp_path, "App.csproj", '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><AssemblyName>App</AssemblyName></PropertyGroup></Project>\n')
    plugin = plugin_for("csharp")
    assert plugin is not None
    assert plugin.detects(tmp_path) is True

    request = make_request(tmp_path)
    result = plugin.run(request)  # type: ignore[union-attr]

    out = console(request)
    assert "[WARN] Client shape: no port/health detected - HEALTHCHECK + default VOLUME + drawer setup omitted (PORT=/HEALTH= forces server shape)" in out
    assert (tmp_path / "Dockerfile-1").is_file()
    assert result is not None


# ---------------------------------------------------------------------- php


def test_php_plugin_full_flow(tmp_path: Path) -> None:
    write(tmp_path, "composer.json", '{"name": "acme/app", "require": {"php": "^8.2"}}\n')

    request = make_request(tmp_path, port="8000", init=True, images={"images.php": "php:8.3-fpm-alpine"})
    result = plugin_for("php").run(request)  # type: ignore[union-attr]

    out = console(request)
    assert "[PASS] PHP image: php:8.3-fpm-alpine (from composer.json)" in out
    assert "[PASS] Overrides applied: PORT=8000 HEALTH=/health" in out
    assert (tmp_path / "Dockerfile-1").is_file()
    assert (tmp_path / "dockerfile.conf").is_file()
    assert result is not None


def test_php_plugin_detects_and_default_flow(tmp_path: Path) -> None:
    write(tmp_path, "composer.json", '{"name": "acme/app", "require": {"php": "^8.2"}}\n')
    plugin = plugin_for("php")
    assert plugin is not None
    assert plugin.detects(tmp_path) is True

    request = make_request(tmp_path)
    result = plugin.run(request)  # type: ignore[union-attr]

    out = console(request)
    assert "[WARN] Client shape: no port/health detected - HEALTHCHECK + default VOLUME + drawer setup omitted (PORT=/HEALTH= forces server shape)" in out
    assert (tmp_path / "Dockerfile-1").is_file()
    assert result is not None


# --------------------------------------------------------------------- node


def test_node_plugin_server_full_flow(tmp_path: Path) -> None:
    write(tmp_path, "package.json", '{"name": "svc", "version": "1.0.0", "main": "src/server.js", "node": "22", "dependencies": {"express": "^4.18.0"}}\n')
    write(tmp_path, "src/server.js", 'const express = require("express");\nconst app = express();\napp.listen(8080);\n')

    request = make_request(tmp_path, port="8080", init=True, stopsignal="SIGTERM", extra_copy="COPY extra.js ./", extra_directives="LABEL node=true")
    result = plugin_for("node").run(request)  # type: ignore[union-attr]

    out = console(request)
    assert "[PASS] Node image: node:22-alpine (from version file)" in out
    assert "[PASS] Overrides applied: PORT=8080 HEALTH=/health" in out
    assert "[PASS] Extra lines inserted before USER" in out
    assert "[PASS] Stopsignal inserted before ENTRYPOINT" in out
    assert "[PASS] Extra directives inserted before ENTRYPOINT" in out
    assert (tmp_path / "Dockerfile-1").is_file()
    assert (tmp_path / "dockerfile.conf").is_file()
    assert result is not None


def test_node_plugin_server_detects_and_default_flow(tmp_path: Path) -> None:
    write(tmp_path, "package.json", '{"name": "svc", "version": "1.0.0", "main": "index.js", "node": "22"}\n')
    write(tmp_path, "index.js", "console.log('hi');\n")
    plugin = plugin_for("node")
    assert plugin is not None
    assert plugin.detects(tmp_path) is True

    request = make_request(tmp_path)
    result = plugin.run(request)  # type: ignore[union-attr]

    out = console(request)
    assert "[WARN] Client shape: no port/health detected - HEALTHCHECK + default VOLUME + drawer setup omitted (PORT=/HEALTH= forces server shape)" in out
    assert (tmp_path / "Dockerfile-1").is_file()
    assert result is not None


def test_node_plugin_spa_full_flow(tmp_path: Path) -> None:
    write(tmp_path, "package.json", '{"name": "spa", "version": "1.0.0", "scripts": {"build": "vite build"}, "dependencies": {"vite": "^5.0.0"}}\n')
    write(tmp_path, "index.html", "<html><body></body></html>\n")

    request = make_request(tmp_path, port="8080", init=True)
    result = plugin_for("node").run(request)  # type: ignore[union-attr]

    out = console(request)
    assert "[PASS] Framework: vite-spa (static site -> nginx, not a Node server)" in out
    assert "[PASS] Overrides applied: PORT=8080 HEALTH=/" in out
    assert "[WARN] No ENTRYPOINT line found - OCI labels skipped" in out
    assert (tmp_path / "Dockerfile-1").is_file()
    assert (tmp_path / "dockerfile.conf").is_file()
    assert result is not None


def test_node_plugin_spa_default_flow(tmp_path: Path) -> None:
    write(tmp_path, "package.json", '{"name": "spa", "version": "1.0.0", "scripts": {"build": "vite build"}, "dependencies": {"vite": "^5.0.0"}}\n')
    write(tmp_path, "index.html", "<html><body></body></html>\n")

    request = make_request(tmp_path, port="8080")
    result = plugin_for("node").run(request)  # type: ignore[union-attr]

    out = console(request)
    assert "[PASS] Framework: vite-spa (static site -> nginx, not a Node server)" in out
    assert (tmp_path / "Dockerfile-1").is_file()
    assert result is not None


# --------------------------------------------------------------------- jvm


def test_kotlin_plugin_detects_and_default_flow(tmp_path: Path) -> None:
    write(tmp_path, "build.gradle.kts", 'plugins { kotlin("jvm") version "1.9.0" }\n')
    write(tmp_path, "gradle/wrapper/gradle-wrapper.properties", "distributionUrl=https://services.gradle.org/distributions/gradle-8.9-bin.zip\n")
    write(tmp_path, ".java-version", "17\n")
    plugin = plugin_for("kotlin")
    assert plugin is not None
    assert plugin.detects(tmp_path) is True

    request = make_request(tmp_path, port="8080")
    result = plugin.run(request)  # type: ignore[union-attr]

    out = console(request)
    assert "[PASS] Java major: 17 (from .java-version)" in out
    assert "[PASS] Overrides applied: PORT=8080 HEALTH=/health" in out
    assert (tmp_path / "Dockerfile-1").is_file()
    assert result is not None

    request_client = make_request(tmp_path)
    result_client = plugin.run(request_client)  # type: ignore[union-attr]
    assert "[WARN] Client shape: no port/health detected - HEALTHCHECK + default VOLUME + drawer setup omitted (PORT=/HEALTH= forces server shape)" in console(request_client)
    assert result_client is not None


def test_swift_plugin_full_flow(tmp_path: Path) -> None:
    write(tmp_path, "Package.swift", '// swift-tools-version:6.0\nimport PackageDescription\n')

    plugin = plugin_for("swift")
    assert plugin is not None
    assert plugin.detects(tmp_path) is True

    request = make_request(tmp_path, port="8080", init=True)
    result = plugin_for("swift").run(request)  # type: ignore[union-attr]

    out = console(request)
    assert "[PASS] Swift image: swift:6.0-amazonlinux2 (from swift-tools-version)" in out
    assert "[PASS] Overrides applied: PORT=8080 HEALTH=/health" in out
    assert (tmp_path / "Dockerfile-1").is_file()
    assert (tmp_path / "dockerfile.conf").is_file()
    assert result is not None


def test_scala_plugin_happy_path(tmp_path: Path) -> None:
    write(tmp_path, "build.sbt", 'name := "demo"\n')

    plugin = plugin_for("scala")
    assert plugin is not None
    assert plugin.detects(tmp_path) is True

    request = make_request(tmp_path, port="9000")
    result = plugin_for("scala").run(request)  # type: ignore[union-attr]

    out = console(request)
    assert "[PASS] Health grace: 60s (JVM)" in out
    assert "[PASS] Overrides applied: PORT=9000 HEALTH=/health" in out
    assert (tmp_path / "Dockerfile-1").is_file()
    assert result is not None


def test_scala_plugin_refuses_unpinned_java(tmp_path: Path) -> None:
    write(tmp_path, "build.sbt", 'name := "demo"\n')
    write(tmp_path, ".java-version", "17\n")

    request = make_request(tmp_path, write_dockerfile_2=False)
    with pytest.raises(Unsupported):
        plugin_for("scala").run(request)  # type: ignore[union-attr]


def test_scala_plugin_refuses_tool_versions_pin(tmp_path: Path) -> None:
    write(tmp_path, "build.sbt", 'name := "demo"\n')
    write(tmp_path, ".tool-versions", "java 11\n")

    request = make_request(tmp_path, write_dockerfile_2=False)
    with pytest.raises(Unsupported):
        plugin_for("scala").run(request)  # type: ignore[union-attr]


def test_elixir_plugin_full_flow(tmp_path: Path) -> None:
    write(tmp_path, "mix.exs", 'defmodule Demo.MixProject do\n  def project do\n    [app: :demo]\n  end\nend\n')
    write(tmp_path, ".tool-versions", "elixir 1.16.0\n")

    plugin = plugin_for("elixir")
    assert plugin is not None
    assert plugin.detects(tmp_path) is True

    request = make_request(tmp_path, port="4000", init=True)
    result = plugin_for("elixir").run(request)  # type: ignore[union-attr]

    out = console(request)
    assert "[PASS] Elixir image: elixir:1.16-alpine (from .tool-versions)" in out
    assert "[PASS] Overrides applied: PORT=4000 HEALTH=/health" in out
    assert (tmp_path / "Dockerfile-1").is_file()
    assert (tmp_path / "dockerfile.conf").is_file()
    assert result is not None


def test_clojure_plugin_java_version_branches(tmp_path: Path) -> None:
    write(tmp_path, "project.clj", '(ns demo.core (:require [ring.core :refer [routes]]))\n')
    write(tmp_path, ".java-version", "17\n")

    plugin = plugin_for("clojure")
    assert plugin is not None
    assert plugin.detects(tmp_path) is True

    request = make_request(tmp_path, port="3000", init=True)
    result = plugin_for("clojure").run(request)  # type: ignore[union-attr]
    out = console(request)
    assert "[PASS] Java major: 17 (from .java-version)" in out
    assert "[PASS] Clojure JDK: 17 (from version file)" in out
    assert "[PASS] Overrides applied: PORT=3000 HEALTH=/health" in out
    assert (tmp_path / "Dockerfile-1").is_file()
    assert (tmp_path / "dockerfile.conf").is_file()
    assert result is not None


def test_clojure_plugin_tool_versions_branch(tmp_path: Path) -> None:
    write(tmp_path, "deps.edn", "{:paths [\"src\"]}\n")
    write(tmp_path, ".tool-versions", "java 11\n")

    request = make_request(tmp_path, port="3000")
    result = plugin_for("clojure").run(request)  # type: ignore[union-attr]
    assert result is not None


def test_haskell_plugin_full_flow(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HASKELL_IMAGE", "haskell:9.8")
    write(tmp_path, "app.cabal", "name: demo\n")

    plugin = plugin_for("haskell")
    assert plugin is not None
    assert plugin.detects(tmp_path) is True

    request = make_request(tmp_path, port="8080", init=True)
    result = plugin_for("haskell").run(request)  # type: ignore[union-attr]

    out = console(request)
    assert "[PASS] Overrides applied: PORT=8080 HEALTH=/health" in out
    assert "[PASS] GHC image: haskell:9.8 (from HASKELL_IMAGE env)" in out
    assert (tmp_path / "Dockerfile-1").is_file()
    assert (tmp_path / "dockerfile.conf").is_file()
    assert result is not None


def test_rust_plugin_full_flow(tmp_path: Path) -> None:
    write(tmp_path, "Cargo.toml", '[package]\nname = "demo"\nversion = "0.1.0"\n')
    write(tmp_path, "rust-toolchain.toml", '[toolchain]\nchannel = "1.90"\n')

    plugin = plugin_for("rust")
    assert plugin is not None
    assert plugin.detects(tmp_path) is True

    request = make_request(tmp_path, port="9000", init=True)
    result = plugin_for("rust").run(request)  # type: ignore[union-attr]

    out = console(request)
    assert "[PASS] Rust image: 1.90-alpine (from rust-toolchain.toml)" in out
    assert "[PASS] Overrides applied: PORT=9000 HEALTH=/health" in out
    assert (tmp_path / "Dockerfile-1").is_file()
    assert (tmp_path / "dockerfile.conf").is_file()
    assert result is not None


# --------------------------------------------------------------------- generic


def test_generic_plugin_detects_and_no_init_flow(tmp_path: Path) -> None:
    plugin = plugin_for("generic")
    assert plugin is not None
    assert plugin.detects(tmp_path) is True

    request = make_request(tmp_path)
    result = plugin.run(request)  # type: ignore[union-attr]

    out = console(request)
    assert "[PASS] Language detected: generic" in out
    assert "[WARN] Language not detected - using generic fallback." in out
    assert (tmp_path / "Dockerfile-1").is_file()
    assert result is not None

    request_init = make_request(tmp_path, init=True)
    result_init = plugin_for("generic").run(request_init)  # type: ignore[union-attr]
    assert (tmp_path / "dockerfile.conf").is_file()
    assert result_init is not None


def test_generic_plugin_unsafe_entrypoint_fatal(tmp_path: Path) -> None:
    write(tmp_path, "bad name.sh", "#!/bin/sh\n")

    request = make_request(tmp_path, write_dockerfile_2=False)
    with pytest.raises(Unsupported):
        plugin_for("generic").run(request)  # type: ignore[union-attr]
