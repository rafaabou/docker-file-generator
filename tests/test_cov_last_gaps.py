"""Last reachable branches needed to hold the 99% coverage gate."""

from __future__ import annotations

import json
from pathlib import Path

from docker_file_generator import manifest, registry
from docker_file_generator.config import _apply_legacy, load_config
from docker_file_generator.detection import common
from docker_file_generator.detection.python_lang import _detect_main_file
from docker_file_generator.render import fpv_lang, generic_lang, node_lang, python_dockerfile, ruby_lang


def test_render_scalar_non_string_values() -> None:
    assert registry.render_scalar(None) == "null"
    assert registry.render_scalar(True) == "true"
    assert registry.render_scalar(False) == "false"
    assert "a" in registry.render_scalar(["a", "b"])


def test_redact_url_credentials() -> None:
    assert manifest.redact("release_assets.asset_url", "https://user:secret@example.com/x") == manifest.REDACTED
    assert manifest.redact("defaults.port", "8080") == "8080"


def test_legacy_config_warnings_and_missing_file(tmp_path: Path) -> None:
    path = tmp_path / "dockerfile.conf"
    path.write_text("# comment\n\nbogus line\nPORT=9100\nunknown.key=1\n", encoding="utf-8")
    values: dict = {}
    sources: dict = {}
    conditions: dict = {}
    warnings: list[str] = []
    _apply_legacy(path, values, sources, conditions, warnings)
    assert "ignored legacy line 3: bogus line" in warnings
    assert "ignored unknown legacy key: unknown.key" in warnings
    _apply_legacy(tmp_path / "missing.conf", values, sources, conditions, warnings)
    assert len(warnings) == 2


def test_string_option_is_coerced(tmp_path: Path) -> None:
    (tmp_path / "dockerfile.yaml").write_text("release_assets:\n  default_release: latest\n", encoding="utf-8")
    config = load_config(tmp_path, environ={})
    assert config.get("release_assets.default_release") == "latest"


def test_health_detection_ignores_unreadable_files(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "app.py").write_text("@app.route('/health')\n", encoding="utf-8")
    original = Path.read_text

    def unreadable_app(self: Path, *args, **kwargs):
        if self.name == "app.py":
            raise OSError("unreadable")
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", unreadable_app)
    assert common.detect_health_endpoint(tmp_path)[2] == "framework default (no health route in source)"


def test_main_file_skips_pycache_named_file(tmp_path: Path) -> None:
    (tmp_path / "__pycache__.py").write_text("", encoding="utf-8")
    assert _detect_main_file(tmp_path) == "main.py"


def test_env_names_skip_excluded_directories(tmp_path: Path) -> None:
    excluded = tmp_path / "node_modules"
    excluded.mkdir()
    (excluded / "secret.py").write_text("os.environ['SECRET_TOKEN']\n", encoding="utf-8")
    assert "SECRET_TOKEN" not in python_dockerfile.detect_env_names(tmp_path)[2]


def test_elixir_detective_lines_warning() -> None:
    facts = fpv_lang.ElixirFacts(warnings=["check mix deps"])
    assert "[WARN] check mix deps" in facts.detective_lines()


def test_fpv_first_match_skips_excluded_dirs(tmp_path: Path) -> None:
    excluded = tmp_path / "node_modules"
    excluded.mkdir()
    (excluded / "config.exs").write_text('getEnv "PORT"\n', encoding="utf-8")
    assert fpv_lang._first_match(tmp_path, r"getEnv", ("*.exs",)) == ""


def test_generic_detective_lines_and_detection(tmp_path: Path) -> None:
    facts = generic_lang.GenericFacts(run_script="run.sh", warnings=["no port detected"])
    lines = facts.detective_lines()
    assert "[PASS] Entrypoint script: run.sh" in lines
    assert "[WARN] no port detected" in lines
    assert generic_lang.detects_generic(tmp_path) is False
    (tmp_path / "requirements.txt").write_text("flask==3.0.3\n", encoding="utf-8")
    assert generic_lang.detects_generic(tmp_path) is False


def test_spa_server_warning_skips_excluded_and_vite_config(tmp_path: Path) -> None:
    (tmp_path / "package.json").write_text(json.dumps({"scripts": {"build": "vite build"}, "devDependencies": {"vite": "^5"}}), encoding="utf-8")
    (tmp_path / "vite.config.js").write_text("server.listen(3000)\n", encoding="utf-8")
    excluded = tmp_path / "node_modules"
    excluded.mkdir()
    (excluded / "server.js").write_text("app.listen(4000)\n", encoding="utf-8")
    assert node_lang.spa_server_warning(tmp_path) is None


def test_python_render_adds_data_volume(tmp_path: Path) -> None:
    (tmp_path / "data").mkdir()
    (tmp_path / "app.py").write_text("app = 1\n", encoding="utf-8")
    _result, facts = python_dockerfile.render_python(tmp_path)
    assert facts.volume_line == 'VOLUME ["/app/data"]'


def test_ruby_detection_and_excluded_port_scan(tmp_path: Path) -> None:
    (tmp_path / "Gemfile").write_text('source "https://rubygems.org"\n', encoding="utf-8")
    assert ruby_lang.detects(tmp_path)
    excluded = tmp_path / "node_modules"
    excluded.mkdir()
    (excluded / "config.ru").write_text("listen 4000\n", encoding="utf-8")
    facts = ruby_lang.detect_ruby(tmp_path)
    assert facts.port == "3000"
