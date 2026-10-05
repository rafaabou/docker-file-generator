from __future__ import annotations

import json

import pytest

from docker_file_generator.config import ConfigError, load_config
from docker_file_generator.manifest import REDACTED, build_manifest, manifest_json
from docker_file_generator.registry import OPTIONS
from docker_file_generator.templating import FragmentError, lint_fragment, render_fragment


def write(tmp_path, name: str, text: str):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_registry_defaults_are_complete():
    assert len(OPTIONS) >= 70
    for item in OPTIONS:
        assert item.key and item.type and item.description and item.affects
    assert len({item.key for item in OPTIONS}) == len(OPTIONS)


def test_precedence_project_over_global(tmp_path):
    write(tmp_path, "dockerfile.yaml", "defaults:\n  port: 9100\n")
    config = load_config(tmp_path, environ={})
    assert config.get("defaults.port") == 9100
    assert config.source("defaults.port").layer == "project config"
    assert config.source("defaults.port").line == 2


def test_precedence_environment_over_project(tmp_path):
    write(tmp_path, "dockerfile.yaml", "defaults:\n  port: 9100\n")
    config = load_config(tmp_path, environ={"PORT": "9200"})
    assert config.get("defaults.port") == 9200
    assert config.source("defaults.port").layer == "environment"


def test_precedence_cli_over_environment(tmp_path):
    write(tmp_path, "dockerfile.yaml", "defaults:\n  port: 9100\n")
    config = load_config(tmp_path, environ={"PORT": "9200"}, cli_overrides={"defaults.port": 9300})
    assert config.get("defaults.port") == 9300
    assert config.source("defaults.port").layer == "CLI"


def test_legacy_conf_is_used_when_no_project_yaml(tmp_path):
    write(tmp_path, "dockerfile.conf", "PORT=9000\nHEALTH=/ready\nD2_ASSET_URL=https://x/y.zip\n")
    config = load_config(tmp_path, environ={})
    assert config.get("defaults.port") == 9000
    assert config.source("defaults.port").layer == "legacy dockerfile.conf"
    assert config.source("defaults.port").line == 1
    assert config.get("defaults.health") == "/ready"
    assert config.get("release_assets.asset_url") == "https://x/y.zip"


def test_project_yaml_replaces_legacy_conf(tmp_path):
    write(tmp_path, "dockerfile.conf", "PORT=9000\n")
    write(tmp_path, "dockerfile.yaml", "defaults:\n  port: 9100\n")
    config = load_config(tmp_path, environ={})
    assert config.get("defaults.port") == 9100
    assert config.source("defaults.port").layer == "project config"


def test_legacy_unknown_key_warns_instead_of_failing(tmp_path):
    write(tmp_path, "dockerfile.conf", "UNKNOWN=1\nPORT=9000\n")
    config = load_config(tmp_path, environ={})
    assert config.warnings
    assert config.get("defaults.port") == 9000


@pytest.mark.parametrize(
    "text,needle",
    [
        ("defaults:\n  bogus: 1\n", "unknown configuration key"),
        ("defaults:\n  port: 1\n  port: 2\n", "duplicate key"),
        ("defaults:\n  port: nope\n", "must be an integer"),
        ("defaults:\n  port: 70000\n", "<= 65535"),
        ("defaults:\n  health: health\n", "must start with /"),
        ("defaults:\n  health_start: soon\n", "duration must look like"),
        ("defaults:\n  compose_bind: 10.0.0.1\n", "must be one of"),
        ("schema:\n  version: 9\n", "unsupported schema version"),
        ("defaults:\n  port: [\n", "invalid YAML"),
    ],
)
def test_strict_validation_reports_file_and_line(tmp_path, text, needle):
    write(tmp_path, "dockerfile.yaml", text)
    with pytest.raises(ConfigError) as excinfo:
        load_config(tmp_path, environ={})
    message = str(excinfo.value)
    assert needle in message
    assert str(tmp_path / "dockerfile.yaml") in message
    assert ":" in message.split(str(tmp_path / "dockerfile.yaml"))[-1]


def test_reference_section_is_allowed(tmp_path):
    write(tmp_path, "dockerfile.yaml", 'dockerfile_instruction_reference:\n  ARG:\n    "ARG name=default"\ndefaults:\n  port: 8081\n')
    config = load_config(tmp_path, environ={})
    assert config.get("defaults.port") == 8081


def test_no_config_uses_registry_defaults(tmp_path):
    write(tmp_path, "dockerfile.yaml", "defaults:\n  port: 9100\n")
    config = load_config(tmp_path, no_config=True, environ={})
    assert config.source("defaults.port").layer == "registry default"


def test_missing_explicit_config_is_an_error(tmp_path):
    with pytest.raises(ConfigError):
        load_config(tmp_path, config_path=tmp_path / "missing.yaml", environ={})


def test_manifest_is_deterministic_and_complete(tmp_path):
    write(tmp_path, "dockerfile.conf", "PORT=9000\n")
    config = load_config(tmp_path, environ={})
    first = manifest_json(build_manifest(config))
    second = manifest_json(build_manifest(load_config(tmp_path, environ={})))
    assert first == second
    payload = json.loads(first)
    assert payload["schema"]["version"] == 1
    assert len(payload["options"]) == len(OPTIONS)
    entry = next(item for item in payload["options"] if item["key"] == "defaults.port")
    assert entry["value"] == 9000
    assert entry["source"] == "legacy dockerfile.conf"
    assert entry["affects"] == ["EXPOSE", "healthcheck", "runtime command"]
    assert entry["result"].startswith("defaults.port affects")
    assert entry["explanation"]
    assert REDACTED not in first


def test_manifest_redacts_credential_values(tmp_path):
    config = load_config(tmp_path, environ={}, cli_overrides={"release_assets.asset_url": "https://user:hunter2@example.com/x.zip"})
    text = manifest_json(build_manifest(config))
    assert "hunter2" not in text
    assert REDACTED in text


def test_manifest_redacts_secret_named_keys(tmp_path):
    from docker_file_generator.manifest import is_secret_key

    assert is_secret_key("backing_services.postgres.password")
    assert is_secret_key("service.api_key")
    assert not is_secret_key("defaults.port")


def test_fragments_render_byte_for_byte():
    rendered = render_fragment("labels.j2", title="Demo", version="1.0.0", license="MIT")
    assert rendered == (
        'LABEL org.opencontainers.image.title="Demo" \\\n'
        '      org.opencontainers.image.version="1.0.0" \\\n'
        '      org.opencontainers.image.licenses="MIT"\n'
    )
    health = render_fragment("healthcheck.j2", start_period="10s", retries=3, path="/health")
    assert "${APP_PORT}" in health
    assert health.endswith("\n")


@pytest.mark.parametrize(
    "text,needle",
    [
        ("{% if x %}{% endif %}", "logic"),
        ("{# hi #}", "comments"),
        ("{%- if x -%}", "whitespace-control"),
        ("RUN a\r\n", "LF line endings"),
        ("ENV X={{ a \n", "unbalanced"),
    ],
)
def test_fragment_lint_rejects_logic_and_control(text, needle):
    with pytest.raises(FragmentError) as excinfo:
        lint_fragment(text, "bad.j2")
    assert needle in str(excinfo.value)