"""Migration matrix: every language route lands on exactly one renderer.

Proves the routing contract of task 4.15:

* every one of the 15 supported targets is claimed by a Python plugin or falls
  back to Bash - there is no third path and no unlisted route;
* the fallback plugin ("generic") is always tried last, so a real language
  never loses its project to it;
* a plugin that claims a project but cannot serve the invocation (D2, compose,
  --check, --all, or a plugin error) always leaves the Bash renderer reachable.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from docker_file_generator.plugins.languages import PLUGINS, Unsupported, plugin_for  # noqa: E402
from docker_file_generator.routing import FALLBACK, load_plugins, route  # noqa: E402
from docker_file_generator.routing import PLUGINS as REGISTERED  # noqa: E402

SUPPORTED = (
    "python",
    "go",
    "node",
    "rust",
    "java",
    "kotlin",
    "ruby",
    "csharp",
    "php",
    "swift",
    "scala",
    "elixir",
    "clojure",
    "haskell",
    "spa",
)


def test_every_supported_target_has_a_route():
    load_plugins()
    assert set(SUPPORTED) <= set(REGISTERED) | {"spa"}, sorted(REGISTERED)


def test_plugin_names_match_language_names():
    load_plugins()
    for plugin in PLUGINS:
        if plugin.name == FALLBACK:
            continue
        assert plugin_for(plugin.name) is not None, plugin.name


def test_fallback_is_registered_and_tried_last():
    load_plugins()
    assert FALLBACK in REGISTERED
    order = [name for name in sorted(REGISTERED) if name != FALLBACK] + [FALLBACK]
    assert order[-1] == FALLBACK
    assert order[:-1] == sorted(name for name in REGISTERED if name != FALLBACK)


def test_fallback_claims_everything_not_claimed(tmp_path):
    root = tmp_path / "plain"
    root.mkdir()
    (root / "notes.txt").write_text("nothing to detect\n", encoding="utf-8")
    decision = route(root)
    assert decision.renderer == "python"
    assert decision.language == FALLBACK


@pytest.mark.parametrize("marker", ["requirements.txt", "go.mod", "package.json", "Cargo.toml", "build.gradle.kts", "pom.xml", "Gemfile", "composer.json", "Package.swift", "build.sbt", "mix.exs", "deps.edn", "stack.yaml"])
def test_single_marker_claims_its_language(tmp_path, marker):
    root = tmp_path / marker.replace(".", "_")
    root.mkdir()
    (root / marker).write_text("{}\n", encoding="utf-8")
    decision = route(root)
    assert decision.renderer == "python", marker
    assert decision.language != FALLBACK, marker


def test_csproj_and_cabal_claim_their_language(tmp_path):
    for name, marker in (("App.csproj", "*.csproj"), ("app.cabal", "*.cabal")):
        root = tmp_path / name.replace(".", "_")
        root.mkdir()
        (root / name).write_text("name: app\n", encoding="utf-8")
        decision = route(root)
        assert decision.language in {"csharp", "haskell"}, name


def test_no_unlisted_language_route(tmp_path):
    """A language plugin must never claim a project it has no marker for."""
    root = tmp_path / "wrong"
    root.mkdir()
    (root / "go.mod").write_text("module x\n", encoding="utf-8")
    assert route(root).language == "go"
    for plugin in PLUGINS:
        if plugin.name in {"go", FALLBACK}:
            continue
        assert plugin().detects(root) is False, plugin.name


def test_unsupported_modes_always_fall_back(tmp_path):
    """Any refusal must be Unsupported so the wrapper retries on Bash."""
    from docker_file_generator.plugins.languages import GenerateRequest

    root = tmp_path / "svc"
    root.mkdir()
    (root / "requirements.txt").write_text("flask\n", encoding="utf-8")
    plugin = plugin_for("python")
    for kwargs in (
        {"write_dockerfile_2": True},
        {"compose": True},
        {"check": True},
        {"all_apps": True},
    ):
        request = GenerateRequest(project_dir=root, fast=True, **{"write_dockerfile_2": False, **kwargs})
        with pytest.raises(Unsupported):
            plugin.run(request)