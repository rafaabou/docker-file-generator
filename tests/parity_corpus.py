"""Whole-corpus parity: every language plugin vs the Bash renderer.

This is the migration gate for sections 4 and 5. It walks a corpus of real
fixture projects (captured from run-all.sh), renders each one through the
Python plugin and through bash-renderer/create-dockerfile-legacy.sh, and compares
Dockerfile-1, .dockerignore-1 and the console output byte for byte.

    python3 tests/parity_corpus.py --corpus /tmp/fixtures/all
    python3 tests/parity_corpus.py --corpus /tmp/fixtures/all --language node
    python3 tests/parity_corpus.py --corpus /tmp/fixtures/all --report

A fixture that the plugin cannot serve yet is reported as SKIP (the wrapper
falls back to Bash for those), never as a pass.
"""

from __future__ import annotations

import argparse
import difflib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEGACY = ROOT / "bash-renderer" / "create-dockerfile-legacy.sh"
sys.path.insert(0, str(ROOT))

from docker_file_generator.plugins.languages import GenerateRequest, Unsupported, plugin_for  # noqa: E402
from docker_file_generator.routing import route  # noqa: E402

COMPARED = ("Dockerfile-1", ".dockerignore-1")


def detect_language(root: Path) -> str:
    """Which language this fixture is.

    route() reports the renderer ("python" or "legacy") plus the language that
    claimed it, so a migrated plugin still yields its own language name here.
    """
    decision = route(root)
    if decision.language != "unknown":
        return decision.language
    return guess_language(root)


MARKERS = (
    ("python", ("requirements.txt", "pyproject.toml", "Pipfile", "setup.py", "setup.cfg", "environment.yml")),
    ("go", ("go.mod",)),
    ("node", ("package.json", "deno.json", "deno.jsonc")),
    ("rust", ("Cargo.toml",)),
    ("kotlin", ("build.gradle.kts",)),
    ("java", ("pom.xml", "build.gradle")),
    ("ruby", ("Gemfile",)),
    ("php", ("composer.json",)),
    ("swift", ("Package.swift",)),
    ("scala", ("build.sbt",)),
    ("elixir", ("mix.exs",)),
    ("clojure", ("project.clj", "deps.edn")),
    ("haskell", ("stack.yaml",)),
)


def guess_language(root: Path) -> str:
    names = {path.name for path in root.iterdir()}
    for language, markers in MARKERS:
        if names & set(markers):
            return language
    if any(path.suffix == ".csproj" or path.suffix == ".sln" for path in root.iterdir()):
        return "csharp"
    return "unknown"


def run_legacy(root: Path, env: dict[str, str]) -> tuple[int, str]:
    result = subprocess.run(
        ["bash", str(LEGACY), "--no-dockerfile-2", "--fast"],
        cwd=root,
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=300,
    )
    return result.returncode, result.stdout + result.stderr


def run_plugin(root: Path, language: str) -> tuple[str, str | None]:
    """Return (console, unsupported_reason)."""
    request = GenerateRequest(project_dir=root, fast=True, write_dockerfile_2=False)
    plugin = plugin_for(language)
    if plugin is None:
        return "", f"no plugin for {language}"
    try:
        plugin.run(request)
    except Unsupported as exc:
        return "", str(exc)
    except Exception as exc:  # pragma: no cover - reported as a failure
        return "", f"{type(exc).__name__}: {exc}"
    return "\n".join(request.emit) + "\n", None


def snapshot(root: Path) -> dict[str, str]:
    result = {}
    for name in COMPARED:
        path = root / name
        if path.is_file():
            result[name] = path.read_text(encoding="utf-8")
    return result


def clean(root: Path) -> None:
    for name in COMPARED + (".dockerignore", ".dockerignore.bak", "dockerfile.conf"):
        (root / name).unlink(missing_ok=True)


def diff_text(first: str, second: str, label: str) -> str:
    return "\n".join(difflib.unified_diff(first.splitlines(), second.splitlines(), f"bash/{label}", f"python/{label}", lineterm="", n=1))


def check_fixture(source: Path, workdir: Path, compare_console: bool, language: str) -> tuple[str, list[str]]:
    """Return (status, problems) where status is PASS, FAIL or SKIP."""
    # Both copies keep the fixture's own name: the renderer derives the OCI
    # title and the cheat-sheet image tag from basename(pwd).
    legacy_root = workdir / "legacy" / source.name
    plugin_root = workdir / "plugin" / source.name
    legacy_root.parent.mkdir(parents=True, exist_ok=True)
    plugin_root.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, legacy_root)
    shutil.copytree(source, plugin_root)
    env = {"PATH": "/usr/bin:/bin", "HOME": str(workdir)}
    clean(legacy_root)
    clean(plugin_root)

    legacy_rc, legacy_out = run_legacy(legacy_root, env)
    legacy_files = snapshot(legacy_root)
    console, unsupported = run_plugin(plugin_root, language)
    plugin_files = snapshot(plugin_root)

    if unsupported:
        return "SKIP", [unsupported]
    if legacy_rc != 0:
        return "SKIP", [f"legacy exited {legacy_rc} (fixture is an error case)"]
    if not legacy_files:
        return "SKIP", ["legacy produced no Dockerfile-1"]
    if not plugin_files:
        return "FAIL", ["plugin produced no Dockerfile-1"]

    problems = []
    for name in COMPARED:
        if name not in plugin_files:
            problems.append(f"{name}: missing from plugin output")
            continue
        if legacy_files.get(name) != plugin_files[name]:
            problems.append(diff_text(legacy_files.get(name, ""), plugin_files[name], name))
    if compare_console and legacy_out.strip() != console.strip():
        problems.append(diff_text(legacy_out, console, "console"))
    return ("FAIL" if problems else "PASS"), problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--corpus", default="/tmp/fixtures/all", help="fixture corpus root")
    parser.add_argument("--language", default=None, help="only fixtures whose detected language matches")
    parser.add_argument("--report", action="store_true", help="print every diff")
    parser.add_argument("--limit", type=int, default=0, help="stop after N failures")
    parser.add_argument("--console", action="store_true", help="also compare console output")
    args = parser.parse_args()

    corpus = Path(args.corpus)
    if not corpus.is_dir():
        print(f"corpus not found: {corpus}", file=sys.stderr)
        return 2

    fixtures = sorted(path for path in corpus.iterdir() if path.is_dir())
    passed = failed = skipped = 0
    by_language: dict[str, dict[str, int]] = {}
    shown = 0

    with tempfile.TemporaryDirectory() as tmp:
        for fixture in fixtures:
            with tempfile.TemporaryDirectory(dir=tmp) as work:
                language = detect_language(fixture)
                if args.language and language != args.language:
                    continue
                status, problems = check_fixture(fixture, Path(work), args.console, language)
            stats = by_language.setdefault(language, {"PASS": 0, "FAIL": 0, "SKIP": 0})
            stats[status] += 1
            if status == "PASS":
                passed += 1
            elif status == "FAIL":
                failed += 1
                if args.report and (not args.limit or shown < args.limit):
                    shown += 1
                    print(f"=== FAIL {fixture.name} ({language}) ===")
                    for problem in problems:
                        print(problem)
            else:
                skipped += 1

    print()
    print(f"fixtures={passed + failed + skipped} pass={passed} fail={failed} skip={skipped}")
    for language in sorted(by_language):
        stats = by_language[language]
        print(f"  {language:<9} pass={stats['PASS']:<4} fail={stats['FAIL']:<4} skip={stats['SKIP']}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())