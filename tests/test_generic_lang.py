"""Generic fallback renderer tests.

The fallback runs for projects no language plugin claims. Its contract is to
keep an existing Dockerfile, otherwise adopt a run script, and stay honest
when neither exists.
"""

from __future__ import annotations

from pathlib import Path

from docker_file_generator.render.generic_lang import detect_generic, render_generic
from docker_file_generator.render.postprocess import RenderOptions


def test_generic_keeps_existing_dockerfile(tmp_path: Path) -> None:
    (tmp_path / "Dockerfile").write_text("FROM scratch\nCMD [\"/app\"]\n", encoding="utf-8")
    facts = detect_generic(tmp_path)
    assert facts.existing_dockerfile is True
    assert "Kept your existing Dockerfile" in "\n".join(facts.detective_lines())
    rendered = render_generic(facts, tmp_path, RenderOptions())
    assert "FROM scratch" in rendered.dockerfile_1
    assert "CMD [\"/app\"]" in rendered.dockerfile_1


def test_generic_uses_run_script(tmp_path: Path) -> None:
    (tmp_path / "run.sh").write_text("#!/bin/sh\nexec ./app\n", encoding="utf-8")
    facts = detect_generic(tmp_path)
    assert facts.existing_dockerfile is False
    assert facts.run_script == "run.sh"
    assert facts.chmod == 'RUN chmod +x "./run.sh"'
    assert facts.run_cmd == 'CMD ["./run.sh"]'
    rendered = render_generic(facts, tmp_path, RenderOptions())
    assert "FROM alpine:" in rendered.dockerfile_1
    assert facts.run_cmd in rendered.dockerfile_1


def test_generic_finds_nested_script(tmp_path: Path) -> None:
    (tmp_path / "bin").mkdir()
    (tmp_path / "bin" / "start.sh").write_text("#!/bin/sh\n", encoding="utf-8")
    facts = detect_generic(tmp_path)
    assert facts.run_script == "bin/start.sh"
    assert facts.run_cmd == 'CMD ["./bin/start.sh"]'


def test_generic_without_entrypoint_is_a_todo(tmp_path: Path) -> None:
    facts = detect_generic(tmp_path)
    assert facts.run_script == ""
    assert facts.fatal == ""
    assert "TODO" in facts.run_cmd
    assert any("No entrypoint found" in line for line in facts.detective_lines())
    rendered = render_generic(facts, tmp_path, RenderOptions())
    assert "EXPOSE 8080" in rendered.dockerfile_1
    assert "# TODO" in rendered.dockerfile_1


def test_generic_multi_stage_builder_runtime(tmp_path: Path) -> None:
    (tmp_path / "run.sh").write_text("#!/bin/sh\nexec ./app\n", encoding="utf-8")
    facts = detect_generic(tmp_path)
    rendered = render_generic(facts, tmp_path, RenderOptions(multi_stage=True))
    text = rendered.dockerfile_1
    assert f"FROM {facts.alpine_image} AS builder" in text
    assert "COPY --from=builder /app /app" in text
    assert f"FROM {facts.alpine_image} AS runtime" in text
    assert 'CMD ["./run.sh"]' in text
    assert "AS builder" not in render_generic(facts, tmp_path, RenderOptions()).dockerfile_1


def test_generic_multi_stage_keeps_existing_dockerfile(tmp_path: Path) -> None:
    (tmp_path / "Dockerfile").write_text("FROM scratch\nCMD [\"/app\"]\n", encoding="utf-8")
    facts = detect_generic(tmp_path)
    rendered = render_generic(facts, tmp_path, RenderOptions(multi_stage=True))
    assert rendered.dockerfile_1.startswith("FROM scratch\n")


def test_generic_honours_overrides(tmp_path: Path) -> None:
    facts = detect_generic(tmp_path, port_override="9000", health_override="/ready")
    assert facts.port == "9000"
    assert facts.health_path == "/ready"
    assert facts.health_guessed is False
    rendered = render_generic(facts, tmp_path, RenderOptions())
    assert "EXPOSE 9000" in rendered.dockerfile_1


def test_generic_refuses_unsafe_script_path(tmp_path: Path) -> None:
    (tmp_path / "bad name.sh").write_text("#!/bin/sh\n", encoding="utf-8")
    facts = detect_generic(tmp_path)
    assert "unsupported characters" in facts.fatal
    assert facts.run_cmd == ""
