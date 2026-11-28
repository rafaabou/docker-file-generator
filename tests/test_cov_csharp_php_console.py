"""Coverage tests for the C#/.NET + PHP renderer, the console emit helpers and shared post-processing.

Targets the branches the legacy-parity suites do not reach: C# csproj variants,
PHP composer/laravel detection, env/secret handling, health/port guessing,
OCI labels, cheat-sheet and client-shape post-processing, and the console
warning/notice paths.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from docker_file_generator.detection.python_lang import PythonFacts
from docker_file_generator.render import console
from docker_file_generator.render.csharp_php_lang import (
    CS_DOCKERIGNORE,
    _xml_value,
    detect_csharp,
    detect_php,
    detects_csharp,
    detects_php,
    php_image,
    php_runtime_block,
    render_csharp,
    render_php,
)
from docker_file_generator.render.postprocess import (
    CLIENT_MARKER,
    EnvScan,
    apply_overrides,
    apply_secrets,
    cheat_sheet,
    client_shape_rewrite,
    env_block,
    finalize,
    health_block,
    image_tag,
    insert_after_workdir,
    insert_before_first,
    regex_names,
    sanitize,
)
from docker_file_generator.render.python_dockerfile import RenderOptions

ASP_NET_PROJ = """<Project Sdk="Microsoft.NET.Sdk.Web">
  <PropertyGroup>
    <TargetFramework>net8.0</TargetFramework>
    <AssemblyName>App</AssemblyName>
  </PropertyGroup>
</Project>
"""

WORKER_PROJ = """<Project Sdk="Microsoft.NET.Sdk.Worker">
  <PropertyGroup>
    <TargetFramework>net8.0</TargetFramework>
  </PropertyGroup>
</Project>
"""

PLAIN_PROJ = """<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <TargetFramework>net8.0</TargetFramework>
  </PropertyGroup>
</Project>
"""

DOTNET_FINALIZE_BODY = [
    "FROM mcr.microsoft.com/dotnet/sdk:8.0 AS builder",
    "WORKDIR /app",
    "COPY *.csproj ./",
    "RUN dotnet restore",
    "COPY . .",
    "RUN dotnet publish -c Release -o out --no-restore",
    "",
    "FROM mcr.microsoft.com/dotnet/aspnet:8.0",
    "WORKDIR /app",
    "COPY --from=builder /app/out .",
    "ENV ASPNETCORE_URLS=http://+:8080",
    "EXPOSE 8080",
    "USER app",
    'ENTRYPOINT ["/usr/bin/tini", "--"]',
    'CMD ["dotnet", "App.dll"]',
]


def write(root: Path, name: str, text: str) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


# ---------- C# detection ----------


def test_csharp_and_php_detection_guards(tmp_path: Path) -> None:
    assert detects_csharp(tmp_path) is False
    assert detects_php(tmp_path) is False
    write(tmp_path, "App.csproj", PLAIN_PROJ)
    assert detects_csharp(tmp_path) is True
    write(tmp_path, "composer.json", '{"require": {"php": "^8.2"}}')
    assert detects_php(tmp_path) is True


def test_xml_value_missing_file_or_missing_tag(tmp_path: Path) -> None:
    assert _xml_value("AssemblyName", tmp_path / "nope.csproj") == ""
    csproj = tmp_path / "App.csproj"
    csproj.write_text("<Project Sdk=\"Microsoft.NET.Sdk\" />\n", encoding="utf-8")
    assert _xml_value("AssemblyName", csproj) == ""


def test_csharp_framework_defaults_to_dotnet_without_projects(tmp_path: Path) -> None:
    facts = detect_csharp(tmp_path)
    assert facts.framework == "dotnet"
    assert facts.package == tmp_path.name
    assert facts.port == "5000"
    assert facts.guessed == ["port", "health"]
    assert facts.health_path == "/health"
    assert facts.health_guessed is True
    assert facts.copy1 == "COPY *.csproj ./"
    assert facts.copy2 == "COPY . ."


def test_csharp_aspnet_and_worker_framework(tmp_path: Path) -> None:
    write(tmp_path, "App.csproj", ASP_NET_PROJ)
    facts = detect_csharp(tmp_path)
    assert facts.framework == "aspnet"
    assert facts.package == "App"
    assert facts.url_env == f"ENV ASPNETCORE_URLS=http://+:{facts.port}"
    assert "[PASS] Package: App" in facts.detective_lines()

    (tmp_path / "App.csproj").unlink()
    write(tmp_path, "Worker.csproj", WORKER_PROJ)
    assert detect_csharp(tmp_path).framework == "worker"
    assert detect_csharp(tmp_path).url_env == ""


def test_csharp_port_health_global_json_multiproject(tmp_path: Path) -> None:
    write(tmp_path, "App.csproj", PLAIN_PROJ)
    (tmp_path / "vendor").mkdir()
    (tmp_path / "vendor" / "App.cs").write_text("class App { }\n", encoding="utf-8")
    assert detect_csharp(tmp_path).port == "5000"

    write(tmp_path, "App.csproj", PLAIN_PROJ)
    write(tmp_path, "appsettings.json", '{"Kestrel": { "Endpoints": { "Default": "http://0.0.0.0:8080" } } }\n')
    facts = detect_csharp(tmp_path)
    assert facts.port == "8080"
    assert facts.guessed == ["health"]

    write(tmp_path, "global.json", '{\n  "sdk": { "version": "8.0.100" }\n}\n')
    assert detect_csharp(tmp_path).dotnet_major == "8"

    write(tmp_path, "App2.csproj", PLAIN_PROJ)
    facts = detect_csharp(tmp_path)
    assert "[PASS] Multi-project dotnet: csproj-first copy (restore layer stays cached)" in facts.notes
    assert facts.copy2 == "COPY . ."
    assert facts.copy1.startswith("COPY App.csproj ./")


def test_csharp_sln_only_copies_solution_file(tmp_path: Path) -> None:
    write(tmp_path, "App.sln", "Microsoft Visual Studio Solution File\n")
    facts = detect_csharp(tmp_path)
    assert facts.copy1.startswith("COPY App.sln ./")
    assert facts.copy2 == "COPY . ."


# ---------- C# render ----------


def _write_csharp_source(root: Path) -> None:
    write(root, "App.csproj", ASP_NET_PROJ)
    write(
        root,
        "App.cs",
        'var builder = WebApplication.CreateBuilder(args);\nvar port = 8080;\nvar url = builder.WebHost.UseUrls("http://0.0.0.0:8080");\napp.MapGet("/health", () => "ok");\nvar conn = "Server=localhost;Database=" + GetEnvironmentVariable("DB_NAME");\n',
    )


def test_render_csharp_aspnet_health_and_labels(tmp_path: Path) -> None:
    _write_csharp_source(tmp_path)
    facts = detect_csharp(tmp_path)
    rendered = render_csharp(facts, tmp_path, RenderOptions())
    text = rendered.dockerfile_1
    assert "FROM mcr.microsoft.com/dotnet/aspnet:8.0" in text
    assert "EXPOSE 8080" in text
    assert "ENV ASPNETCORE_URLS=http://+:8080" in text
    assert "HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \\\n  CMD curl -sf http://localhost:8080/health || exit 1" in text
    assert f'ENTRYPOINT ["/usr/bin/tini", "--", "dotnet", "{facts.package}.dll"]' in text
    assert rendered.client_shape is False
    assert 'LABEL org.opencontainers.image.title="' in text
    assert "ARG DB_NAME" in text


def test_render_csharp_client_shape_when_guessing(tmp_path: Path) -> None:
    write(tmp_path, "App.csproj", PLAIN_PROJ)
    facts = detect_csharp(tmp_path)
    rendered = render_csharp(facts, tmp_path, RenderOptions())
    assert rendered.client_shape is True
    assert CLIENT_MARKER in rendered.dockerfile_1


def test_render_csharp_overrides_port_and_health(tmp_path: Path) -> None:
    _write_csharp_source(tmp_path)
    facts = detect_csharp(tmp_path)
    rendered = render_csharp(facts, tmp_path, RenderOptions(port="9090", health="/ping"))
    text = rendered.dockerfile_1
    assert "EXPOSE 9090" in text
    assert "ENV ASPNETCORE_URLS=http://+:9090" in text
    assert "http://localhost:9090/ping" in text
    assert "# To enable: add a real health endpoint" not in text


# ---------- PHP detection / rendering ----------


PHP_COMPOSER_LARAVEL = json.dumps({"require": {"php": "^8.2", "laravel/framework": "^11.0"}}) + "\n"


def test_php_image_variants(tmp_path: Path) -> None:
    (tmp_path / "composer.json").write_text(json.dumps({"require": {"php": "^8.1", "ext-pdo_mysql": "^3.0"}}) + "\n", encoding="utf-8")
    assert php_image(tmp_path) == ("php:8.1-fpm-alpine", "composer.json")
    (tmp_path / "composer.json").unlink()
    write(tmp_path, ".tool-versions", "php 8.3.5\n")
    assert php_image(tmp_path) == ("php:8.3-fpm-alpine", ".tool-versions")
    (tmp_path / ".tool-versions").unlink()
    assert php_image(tmp_path) == ("php:8.2-fpm-alpine", "registry default")


def test_php_frameworks_from_composer(tmp_path: Path) -> None:
    for composer, framework in (
        ('{"require": {"laravel/framework": "^11.0"}}', "laravel"),
        ('{"require": {"symfony/console": "^7.0"}}', "symfony"),
        ('{"require": {"cakephp/cakephp": "^5.0"}}', "cakephp"),
    ):
        write(tmp_path, "composer.json", composer + "\n")
        assert detect_php(tmp_path).framework == framework


def test_php_runtime_block_substitutes_port_docroot_health_volume() -> None:
    block = php_runtime_block("8080", "/var/www/html/public", "HEALTHY", 'VOLUME ["/data"]')
    assert "EXPOSE 8080" in block
    assert "root /var/www/html/public;" in block
    assert "HEALTHY" in block
    assert 'VOLUME ["/data"]' in block
    assert "listen = 127.0.0.1:9000" in block


def test_php_detect_full_facts(tmp_path: Path) -> None:
    write(tmp_path, "composer.json", PHP_COMPOSER_LARAVEL)
    write(tmp_path, "composer.lock", "{}\n")
    write(tmp_path, "public/index.php", "<?php // /health\n")
    facts = detect_php(tmp_path)
    assert facts.framework == "laravel"
    assert facts.image == "php:8.2-fpm-alpine"
    assert facts.image_source == "composer.json"
    assert facts.deps_copy == "COPY composer.json composer.lock ./"
    assert facts.pecl_run == ""
    assert facts.docroot == "/var/www/html/public"

    write(tmp_path, "auth.json", "{}\n")
    assert detect_php(tmp_path).run_prefix.startswith("RUN --mount=type=secret,id=composer")

    write(tmp_path, "composer.json", json.dumps({"require": {"php": "^8.2", "ext-pdo_mysql": "^3.0"}}) + "\n")
    facts = detect_php(tmp_path)
    assert "pdo_mysql" in facts.extensions
    assert "opcache" in facts.extensions
    assert facts.pecl_run == ""


def test_php_detect_port_and_framework_lines(tmp_path: Path) -> None:
    write(tmp_path, "composer.json", PHP_COMPOSER_LARAVEL)
    write(tmp_path, "public/index.php", "<?php // /health\n")
    facts = detect_php(tmp_path)
    assert facts.port == "8000"
    assert "[PASS] Framework: laravel" in facts.detective_lines()[1]

    (tmp_path / "vendor").mkdir()
    (tmp_path / "vendor" / "legacy.php").write_text("<?php // PORT=9999\n", encoding="utf-8")
    write(tmp_path, "zzz_port.php", "<?php define('PORT', 8080); ?>\n")
    assert detect_php(tmp_path).port == "8080"

    write(tmp_path, "composer.json", json.dumps({"require": {"php": "^8.2", "ext-redis": "^5.3"}}) + "\n")
    assert "redis" in detect_php(tmp_path).pecl_run


def test_render_php_laravel_runtime_tail(tmp_path: Path) -> None:
    write(tmp_path, "composer.json", PHP_COMPOSER_LARAVEL)
    write(tmp_path, "composer.lock", "{}\n")
    write(tmp_path, "public/index.php", "<?php // /health\n")
    facts = detect_php(tmp_path)
    rendered = render_php(facts, tmp_path, RenderOptions())
    text = rendered.dockerfile_1
    assert "FROM php:8.2-fpm-alpine" in text
    assert "COPY --from=composer:2 /usr/bin/composer /usr/bin/composer" in text
    assert "WORKDIR /var/www/html" in text
    assert "COPY composer.json composer.lock ./" in text
    assert "EXPOSE 8000" in text
    assert 'ENTRYPOINT ["/sbin/tini", "--"]' in text
    assert 'CMD ["/usr/bin/supervisord", "-c", "/etc/supervisord.conf"]' in text
    assert "ENV APP_ENV=production" in text


# ---------- postprocess helpers ----------


def test_insert_helpers() -> None:
    assert insert_before_first(["FROM scratch"], "ENTRYPOINT ", "STOPSIGNAL SIGTERM") == ["FROM scratch", "STOPSIGNAL SIGTERM"]
    lines = insert_before_first(["FROM x", "USER app", "ENTRYPOINT [\"/x\"]"], "ENTRYPOINT ", "STOPSIGNAL SIGTERM")
    assert lines == ["FROM x", "USER app", "STOPSIGNAL SIGTERM", "ENTRYPOINT [\"/x\"]"]
    assert insert_after_workdir(["FROM x", "WORKDIR /app", "USER app"], "ARG FOO=1\nENV FOO=${FOO}") == [
        "FROM x",
        "WORKDIR /app",
        "ARG FOO=1",
        "ENV FOO=${FOO}",
        "USER app",
    ]


def test_apply_secrets_env_block_overrides_health(tmp_path: Path) -> None:
    (tmp_path / ".npmrc").write_text("registry=example\n", encoding="utf-8")
    text, dockerignore, flags = apply_secrets("FROM node\n", tmp_path, "base\n")
    assert flags == " --secret id=npmrc,src=.npmrc"
    assert dockerignore == "base\n.npmrc\n"
    _, dockerignore2, _flags2 = apply_secrets("FROM node\n", tmp_path, "base\n.npmrc\n")
    assert dockerignore2 == "base\n.npmrc\n"

    assert env_block(["FOO"], ["BAR"]) == "ARG FOO\nENV FOO=${FOO}\n# ARG BAR (secret-like: pass at deploy with --build-arg or -e, never baked)\n"
    assert env_block([], [], static=True) == ""
    assert env_block(["FOO"], [], static=True) == "ARG FOO"

    text = 'FROM x\nEXPOSE 5000\nCMD ["dotnet", "App.dll"]\nENV ASPNETCORE_URLS=http://+:5000\nHEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \\\n  CMD curl -sf http://localhost:5000/health || exit 1\n'
    options = RenderOptions(port="8080", health="/ping")
    out = apply_overrides(text, options, "5000", "/health")
    assert "EXPOSE 8080" in out
    assert "ENV ASPNETCORE_URLS=http://+:8080" in out
    assert "http://localhost:8080/ping" in out


def test_cheat_sheet_and_health_block_helpers() -> None:
    text = cheat_sheet("app", ["DATABASE_URL"], ["API_TOKEN"], " --secret id=composer,src=auth.json", "8080", client_shape=False)
    assert "# docker build -t app:1 -f Dockerfile-1 --build-arg DATABASE_URL=... --secret id=composer,src=auth.json ." in text
    assert "# docker run --rm \\" in text
    assert "#   -p 8080:8080 \\" in text
    assert "#   app:1" in text
    client = cheat_sheet("app", ["DATABASE_URL"], [], "", "8080", client_shape=True)
    assert "#   app:1" in client
    plain_client = cheat_sheet("app", [], [], "", "8080", client_shape=True)
    assert "# docker run --rm app:1" in plain_client
    assert "# docker run --rm -p 8080:8080 app:1" in cheat_sheet("app", [], [], "", "8080", client_shape=False)

    assert health_block("8080", "/health", True, start="10s").startswith("# HEALTHCHECK omitted: no health route found in source")
    assert health_block("8080", "/health", False, start="30s") == "HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \\\n  CMD wget -qO- http://localhost:8080/health || exit 1"
    assert sanitize("My App!!") == "MyApp"
    assert sanitize("") == "my-app"
    assert image_tag("My_App") == "my_app"


def test_finalize_csharp_env_static_and_overrides(tmp_path: Path) -> None:
    write(tmp_path, "App.csproj", PLAIN_PROJ)
    write(
        tmp_path,
        "App.cs",
        'var conn = "Server=localhost;Database=" + GetEnvironmentVariable("DB_NAME");\n',
    )
    env_scan = EnvScan(patterns=(regex_names(r'GetEnvironmentVariable\("([A-Za-z_][A-Za-z0-9_]*)"\)'),), includes=("*.cs",), label="csharp env names")
    rendered = finalize(
        DOTNET_FINALIZE_BODY,
        CS_DOCKERIGNORE,
        tmp_path,
        RenderOptions(),
        detected_port="8080",
        detected_health="/health",
        guessed=[],
        env_scan=env_scan,
        static_env=True,
        oci_title="my-app",
    )
    assert rendered.env_names == ["DB_NAME"]
    assert rendered.env_secret_names == []
    assert rendered.localhost_names == ["DB_NAME"]
    assert "ARG DB_NAME" in rendered.dockerfile_1
    assert "ENV DB_NAME" not in rendered.dockerfile_1


def test_finalize_csharp_secret_rewrites_extra_and_oci(tmp_path: Path) -> None:
    rendered = finalize(
        DOTNET_FINALIZE_BODY,
        CS_DOCKERIGNORE,
        tmp_path,
        RenderOptions(extra_copy="RUN echo extra", extra_run="", stopsignal="SIGTERM", extra_directives="RUN echo directive"),
        detected_port="8080",
        detected_health="/health",
        guessed=[],
        secret_rewrites=((r"^FROM .*$", "FROM scratch", re.MULTILINE),),
        oci_title="my-app",
    )
    text = rendered.dockerfile_1
    assert "FROM scratch" in text
    assert "RUN echo extra" in text
    assert "STOPSIGNAL SIGTERM" in text
    assert "RUN echo directive" in text
    assert 'LABEL org.opencontainers.image.title="my-app"' in text


def test_finalize_oci_skipped_without_entrypoint(tmp_path: Path) -> None:
    rendered = finalize(
        ["FROM nginx\n", "USER app\n"],
        "node_modules\n",
        tmp_path,
        RenderOptions(),
        detected_port="8080",
        detected_health="/health",
        guessed=[],
        oci_title="my-app",
        append_oci_no_entrypoint=True,
    )
    assert rendered.oci_skipped is True
    assert "LABEL org.opencontainers.image.title" not in rendered.dockerfile_1


# ---------- console helpers ----------


def test_console_host_tools_lines_ok_and_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda name: f"/usr/bin/{name}" if name == "git" else None)
    lines = console.host_tools_lines()
    assert lines[0] == "--- Host Tools ---"
    assert lines[1].startswith("[OK]   bash ")
    assert any(line.startswith("[OK]   git") for line in lines)
    assert "[MISS] docker (--check step) -> sudo apt-get install -y docker.io" in lines
    assert "[MISS] hadolint (Dockerfile lint) -> sudo apt-get install -y hadolint" in lines
    assert "[MISS] shellcheck (script lint) -> sudo apt-get install -y shellcheck" in lines
    assert lines[-1] == ""


def test_console_host_tools_lines_bash_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    def _boom(*args: object, **kwargs: object) -> object:
        raise OSError("no bash")

    monkeypatch.setattr(console.subprocess, "run", _boom)
    monkeypatch.setattr(shutil, "which", lambda name: None)
    lines = console.host_tools_lines()
    assert "[WARN] bash unknown too old - need 4+" in lines


def test_console_env_lines_variants() -> None:
    lines = console.env_lines([], ["API_TOKEN"], None, None, total=12)
    assert "[WARN] 12 env names found - keeping first 10, add the rest with EXTRA_* or --build-arg" in lines
    assert "[WARN] Secret-like env names found - left commented, pass values at deploy" in lines
    assert "[PASS] Env names: (none public)" in lines
    lines = console.env_lines(["FOO"], [], ["FOO"], ["DATABASE_URL"])
    assert "[PASS] Env names: FOO" in lines
    assert "[WARN] Localhost defaults (unreachable from inside containers - pass -e at deploy): FOO" in lines
    assert "[WARN] Credentialed URLs detected: DATABASE_URL - provide them at runtime; no credentials are written to compose.yaml" in lines


def test_console_activate_dockerignore(tmp_path: Path) -> None:
    (tmp_path / ".dockerignore-1").write_text("node_modules\n", encoding="utf-8")
    assert console.activate_dockerignore(tmp_path, dry_run=True) == ["Activated: .dockerignore (from .dockerignore-1)"]
    (tmp_path / ".dockerignore").write_text("old\n", encoding="utf-8")
    lines = console.activate_dockerignore(tmp_path, dry_run=False)
    assert lines[0] == "Backed up your .dockerignore to .dockerignore.bak"
    assert lines[-1] == "Activated: .dockerignore (from .dockerignore-1)"
    assert (tmp_path / ".dockerignore").read_text(encoding="utf-8") == "node_modules\n"
    assert (tmp_path / ".dockerignore.bak").read_text(encoding="utf-8") == "old\n"
    (tmp_path / ".dockerignore").write_text("changed\n", encoding="utf-8")
    (tmp_path / ".dockerignore.bak").write_text("previous\n", encoding="utf-8")
    lines = console.activate_dockerignore(tmp_path, dry_run=False)
    assert "[WARN] .dockerignore.bak already exists - your original stays there, not overwritten" in lines
    assert lines[-1] == "Activated: .dockerignore (from .dockerignore-1)"


def test_console_summary_lines_raw_and_python() -> None:
    text = "\n".join(console.summary_lines_raw("php", "laravel", "8000", "/health", ["port", "health"]))
    assert "  Language:     php" in text
    assert "  Framework:    laravel" in text
    assert f"  Port:         {8000}" in text
    assert "  Health:       /health" in text
    assert f"  Guessed:     {' '.join(sorted(set(['port', 'health'])))} (fix: PORT=8080 HEALTH=/ping ./create-dockerfile.sh)" in text
    text = "\n".join(console.summary_lines_raw("csharp", "", "5000", "/health", []))
    assert "  Framework:    N/A" in text
    facts = PythonFacts(framework="flask")
    text = "\n".join(console.summary_lines(facts, "5000", "/health", []))
    assert "  Language:     python" in text
    assert "  Framework:    flask" in text
    text = "\n".join(console.summary_lines(facts, "5000", "/health", ["port"]))
    assert "  Guessed:     port (fix: PORT=8080 HEALTH=/ping ./create-dockerfile.sh)" in text


def test_console_next_steps_lines() -> None:
    text = "\n".join(console.next_steps_lines("8080", "/health", [], [], "", "", "php"))
    assert "    docker build -t my-app:1 -f Dockerfile-1 ." in text
    assert "    docker run -d -p 8080:8080 --name my-app my-app:1" in text
    assert "  Verify:  curl -s localhost:8080/health" in text
    assert "  Logs:    docker logs my-app" in text
    assert "  Stop:    docker stop my-app" in text

    text = "\n".join(console.next_steps_lines("8080", "/health", ["DATABASE_URL"], [], "", "", "php"))
    assert "    (detected env names: DATABASE_URL - pass values with --build-arg NAME=value or -e NAME=value)" in text

    text = "\n".join(console.next_steps_lines("8080", "/health", [], [], "", ".npmrc auth.json ", "php"))
    assert "    docker build -t my-app:1 -f Dockerfile-1 ." in text
    assert "    (private registry files used: .npmrc auth.json - never baked into the image)" in text

    for framework, expected in (
        ("rails", "  Migrate: docker exec my-app bundle exec rails db:migrate (before traffic)"),
        ("django", "  Migrate: docker exec my-app python manage.py migrate (before traffic)"),
        ("phoenix", "  Secret:  docker run -e SECRET_KEY_BASE=$(mix phx.gen.secret) ..."),
        ("laravel", "  Secret:  docker run -e APP_KEY=$(php artisan key:generate --show) ..."),
    ):
        assert expected in "\n".join(console.next_steps_lines("8080", "/health", [], [], "", "", framework))

    text = "\n".join(console.next_steps_lines("8080", "/health", [], [], "", "", "php", compose=True, env_created=True))
    assert "  Compose: docker compose up -d   (reads compose.yaml + .env - random passwords, never overwritten)" in text
    text = "\n".join(console.next_steps_lines("8080", "/health", [], [], "", "", "php", compose=True))
    assert "  Compose: docker compose up -d   (reads compose.yaml)" in text


def test_console_static_check_lines(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda name: None)
    lines = console.static_check_lines(tmp_path, fast=False)
    assert "(docker not found - skipping build check)" in lines
    assert "(hadolint not found - skipping Dockerfile lint; install: see Host tools above)" in lines
    assert lines[-1] == ""
    assert console.static_check_lines(tmp_path, fast=True) == ["(--fast: skipping docker build check)", "(--fast: skipping hadolint)", ""]


def test_console_static_check_lines_docker_and_hadolint_ok(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda name: f"/usr/bin/{name}")
    monkeypatch.setattr(
        console.subprocess,
        "run",
        lambda *args, **kwargs: type("R", (), {"returncode": 0, "stdout": ""})(),
    )
    lines = console.static_check_lines(tmp_path, fast=False)
    assert "[PASS] docker build --check: Dockerfile-1 OK" in lines
    assert "[PASS] hadolint: Dockerfile-1 clean (besides accepted rules)" in lines


def test_console_static_check_docker_too_old_and_hadolint_findings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda name: f"/usr/bin/{name}" if name in {"docker", "hadolint"} else None)

    def _failing(*args: object, **kwargs: object) -> object:
        return type("R", (), {"returncode": 1, "stdout": "Dockerfile-1:1 DL9999 custom finding\n"})()

    monkeypatch.setattr(console.subprocess, "run", _failing)
    lines = console.static_check_lines(tmp_path, fast=False)
    assert "(docker too old for 'build --check' - skipping static check)" in lines
    assert "[WARN] hadolint found issues in Dockerfile-1:" in lines
    assert any("DL9999 custom finding" in line for line in lines)


def test_console_static_check_docker_buildx_fallback(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda name: f"/usr/bin/{name}" if name == "docker" else None)

    calls = {"n": 0}

    def _flaky(*args: object, **kwargs: object) -> object:
        calls["n"] += 1
        return type("R", (), {"returncode": 1 if calls["n"] == 1 else 0, "stdout": ""})()

    monkeypatch.setattr(console.subprocess, "run", _flaky)
    lines = console.static_check_lines(tmp_path, fast=False)
    assert "[PASS] docker build --check: Dockerfile-1 OK" in lines


def test_console_static_check_docker_flagged(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda name: f"/usr/bin/{name}" if name == "docker" else None)

    calls = {"n": 0}

    def _flagged(*args: object, **kwargs: object) -> object:
        calls["n"] += 1
        return type("R", (), {"returncode": 0 if calls["n"] == 1 else 1, "stdout": ""})()

    monkeypatch.setattr(console.subprocess, "run", _flagged)
    lines = console.static_check_lines(tmp_path, fast=False)
    assert "[WARN] docker build --check flagged Dockerfile-1 (run it yourself to see why)" in lines


def test_console_identity_lines_and_sanitize() -> None:
    lines = console.identity_lines()
    assert lines[0] == "Docker File Generator"
    assert lines[-1] == "2026"
    assert console.sanitize_title("My App!!") == "MyApp"
    assert console.sanitize_title("") == "my-app"
    assert console.image_tag("My App") == "myapp"


def test_console_detective_lines_python() -> None:
    facts = PythonFacts(framework="fastapi", web_server="uvicorn", module="main", app_var="app", port="5001", health_path="/health")
    lines = console.detective_lines(facts)
    assert lines[0] == "=== Detective Results ==="
    assert "[PASS] Framework: fastapi" in lines
    assert "[PASS] Web server: uvicorn" in lines
    assert "[PASS] Module: main:app" in lines
    assert "[PASS] Port: 5001" in lines


# ---------- client shape rewrite ----------


def test_client_shape_rewrite_replaces_healthcheck_and_drops_volume() -> None:
    text = (
        "FROM nginx\n"
        "HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \\\n"
        "  CMD wget -qO- http://localhost:8080/health || exit 1\n"
        'VOLUME ["/data", "/logs"]\n'
        "USER app\n"
    )
    out = client_shape_rewrite(text)
    assert CLIENT_MARKER in out
    assert "HEALTHCHECK --interval=30s" not in out
    assert "  CMD wget -qO-" not in out
    assert 'VOLUME ["/data", "/logs"]' not in out
    assert "USER app" in out
