"""Regression tests for the generated docker build/run cheat-sheet.

The image reference must be the final argument. Options such as ``-p`` and
``-e`` placed after the image become the container command instead of Docker
options.
"""

from __future__ import annotations

from types import SimpleNamespace

from docker_file_generator.render.postprocess import cheat_sheet
from docker_file_generator.render.python_dockerfile import RenderOptions, _cheat_sheet


def _assert_image_is_last(text: str, tag: str) -> None:
    lines = [line for line in text.splitlines() if line.startswith("#")]
    run_start = next(i for i, line in enumerate(lines) if line.startswith("# docker run"))
    run_lines = lines[run_start:]
    assert run_lines[-1] == f"#   {tag}:1"
    assert not any(f"{tag}:1 -p" in line for line in run_lines)


def test_generic_cheat_sheet_port_before_image():
    text = cheat_sheet("app", [], [], "", "8080", client_shape=False)
    assert "# docker run --rm -p 8080:8080 app:1" in text
    assert "app:1 -p 8080:8080" not in text


def test_generic_cheat_sheet_envs_and_port_before_image():
    text = cheat_sheet(
        "app",
        ["DATABASE_URL"],
        ["API_TOKEN"],
        "",
        "8080",
        client_shape=False,
    )
    _assert_image_is_last(text, "app")
    run_lines = [line for line in text.splitlines() if line.startswith("# ")]
    assert any("-p 8080:8080" in line for line in run_lines)
    assert any("-e DATABASE_URL=..." in line for line in run_lines)


def test_python_cheat_sheet_envs_and_port_before_image():
    options = RenderOptions(image_tag="app")
    facts = SimpleNamespace(guessed=set())
    text = _cheat_sheet(
        options,
        ["DATABASE_URL"],
        ["API_TOKEN"],
        "",
        "8080",
        facts,
    )
    _assert_image_is_last(text, "app")
    assert any("-p 8080:8080" in line for line in text.splitlines())


def test_python_cheat_sheet_client_shape_keeps_image_last():
    options = RenderOptions(image_tag="app")
    facts = SimpleNamespace(guessed={"port", "health"})
    text = _cheat_sheet(options, ["DATABASE_URL"], [], "", "8080", facts)
    _assert_image_is_last(text, "app")
