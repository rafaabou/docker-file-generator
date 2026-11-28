"""Small remaining branches not exercised by the module-focused coverage files."""

from __future__ import annotations

from docker_file_generator.detection.python_lang import PythonFacts
from docker_file_generator.render import console
from docker_file_generator.render.postprocess import CLIENT_MARKER, client_shape_rewrite


def test_console_detective_lines_rare_python_fields() -> None:
    facts = PythonFacts(
        special_tools="gunicorn",
        package_manager="conda",
        conda_prefix="/opt/conda",
        conda_prefix_declared=True,
        warnings=["check requirements"],
        django_static="collectstatic at build",
        web_server="gunicorn",
        server_guaranteed=False,
    )
    lines = console.detective_lines(facts)
    assert "[PASS] Special tools: gunicorn" in lines
    assert "[PASS] Conda prefix: /opt/conda (from environment.yml)" in lines
    assert "[WARN] check requirements" in lines
    assert "[PASS] Django statics: collectstatic at build" in lines


def test_client_shape_rewrite_collapses_rust_user_setup() -> None:
    text = "\n".join(
        [
            "FROM alpine",
            "HEALTHCHECK CMD wget -q -O /dev/null http://localhost:8080/health || exit 1",
            "RUN echo dropped-by-healthcheck-rewrite",
            "RUN addgroup -S app && adduser -S app -G app && \\",
            "    mkdir -p /data /logs && \\",
            "    chown -R app:app /data /logs",
            "RUN echo skipped-by-collapse",
            "RUN echo kept",
            "",
        ]
    )
    result = client_shape_rewrite(text)
    assert CLIENT_MARKER in result
    assert "RUN addgroup -S app && adduser -S app -G app\n" in result
    assert "&& \\" not in result
    assert "RUN echo kept" in result
    assert "RUN echo skipped-by-collapse" not in result
