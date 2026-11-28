"""Node and SPA detection tests.

The Node renderer has more detection branches than the other plugins, so these
tests pin the branches users actually hit: framework, lockfile, Deno, ts-node,
private registry and nginx settings. Each test also renders once to prove the
detected facts reach the Dockerfile.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from docker_file_generator.render.node_lang import detect_node, detect_spa, render_node, render_spa
from docker_file_generator.render.python_dockerfile import RenderOptions


def write(root: Path, name: str, text: str) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def package(root: Path, **fields: object) -> None:
    write(root, "package.json", json.dumps({"name": "svc", "main": "src/server.js", **fields}))


@pytest.mark.parametrize(
    ("dep", "framework"),
    [("express", "express"), ("fastify", "fastify"), ("@nestjs/common", "nestjs"), ("@hapi/hapi", "hapi"), ("koa", "koa")],
)
def test_detect_node_framework_port_and_health(tmp_path: Path, dep: str, framework: str) -> None:
    package(tmp_path, dependencies={dep: "^1.0.0"})
    write(tmp_path, "src/server.js", 'app.listen(process.env.PORT || 8080);\napp.get("/ping", handler);\n')
    facts = detect_node(tmp_path)
    assert facts.framework == framework
    assert facts.port == "8080"
    assert facts.main_file == "src/server.js"
    assert facts.health_path == "/ping"
    assert facts.health_guessed is False
    assert f"[PASS] Framework: {framework}" in facts.detective_lines()
    assert "EXPOSE 8080" in render_node(facts, tmp_path, RenderOptions()).dockerfile_1


@pytest.mark.parametrize(
    ("lock", "manager", "install"),
    [
        ("pnpm-lock.yaml", "pnpm", "pnpm i --frozen-lockfile"),
        ("yarn.lock", "yarn", "yarn install --frozen-lockfile"),
        ("bun.lockb", "bun", "bun install --frozen-lockfile"),
        ("package-lock.json", "npm", "npm ci"),
    ],
)
def test_detect_node_lockfile_drives_install(tmp_path: Path, lock: str, manager: str, install: str) -> None:
    package(tmp_path, scripts={"build": "tsc"})
    write(tmp_path, lock, "")
    facts = detect_node(tmp_path)
    assert facts.package_manager == manager
    assert install in facts.install
    rendered = render_node(facts, tmp_path, RenderOptions())
    assert install in rendered.dockerfile_1
    assert "RUN npm run build --if-present" in rendered.dockerfile_1


def test_detect_node_pinned_package_managers(tmp_path: Path) -> None:
    package(tmp_path, packageManager="yarn@4.1.0")
    write(tmp_path, "yarn.lock", "")
    facts = detect_node(tmp_path)
    assert facts.package_manager == "yarn"
    assert "corepack prepare yarn@4.1.0" in facts.install
    assert "yarn workspaces focus" in facts.prune


def test_detect_node_deno(tmp_path: Path) -> None:
    write(tmp_path, "deno.json", '{"tasks": {"start": "deno run --allow-net main.ts", "build": "deno bundle"}}')
    write(tmp_path, "main.ts", "Deno.serve(() => new Response('ok'));\n")
    facts = detect_node(tmp_path)
    assert facts.package_manager == "deno"
    assert facts.deps_copy == "COPY deno.json ./"
    assert facts.build == "RUN deno task build"
    assert facts.run_cmd == 'CMD ["deno", "task", "start"]'
    rendered = render_node(facts, tmp_path, RenderOptions())
    assert "denoland/deno:alpine" in rendered.dockerfile_1
    assert 'CMD ["deno", "task", "start"]' in rendered.dockerfile_1


def test_detect_node_ts_node_keeps_dev_deps_and_mounts_npmrc(tmp_path: Path) -> None:
    package(tmp_path, main="src/index.ts", dependencies={"ts-node": "^10.9.0"})
    write(tmp_path, "src/index.ts", "console.log('hello');\n")
    write(tmp_path, ".npmrc", "//registry.example.com/:_authToken=secret\n")
    facts = detect_node(tmp_path)
    assert facts.special_tools == "ts-node"
    assert facts.run_cmd == 'CMD ["ts-node", "src/index.ts"]'
    assert facts.prune == ""
    assert facts.npmrc is True
    assert any("Private registry" in note for note in facts.post_manager_notes)
    rendered = render_node(facts, tmp_path, RenderOptions())
    assert "--mount=type=secret,id=npmrc" in rendered.dockerfile_1


def test_detect_spa_reads_nginx_conf(tmp_path: Path) -> None:
    package(tmp_path, scripts={"build": "vite build"}, devDependencies={"vite": "^5.0.0"})
    write(tmp_path, "index.html", "<html></html>\n")
    write(tmp_path, "nginx.conf", "server {\n  listen 8080;\n  location = /healthz { return 200; }\n}\n")
    facts = detect_spa(tmp_path)
    assert facts.framework == "vite-spa"
    assert facts.port == "8080"
    assert facts.health_path == "/healthz"
    assert facts.guessed == []
    rendered = render_spa(facts, tmp_path, RenderOptions())
    assert "EXPOSE 8080" in rendered.dockerfile_1
    assert "nginx:1.30-alpine" in rendered.dockerfile_1


def test_detect_spa_defaults_and_custom_nginx_image(tmp_path: Path) -> None:
    package(tmp_path, scripts={"build": "vue-cli-service build"}, devDependencies={"@vue/cli-service": "^5.0.0"})
    write(tmp_path, "public/index.html", "<html></html>\n")
    write(tmp_path, "pnpm-lock.yaml", "")
    facts = detect_spa(tmp_path, nginx_image_env="nginx:1.29-alpine")
    assert facts.framework == "vue-spa"
    assert facts.port == "80"
    assert facts.health_path == "/"
    assert facts.guessed == ["port"]
    assert facts.package_manager == "pnpm"
    assert "pnpm i --frozen-lockfile" in facts.install
    assert facts.nginx_image == "nginx:1.29-alpine"
    rendered = render_spa(facts, tmp_path, RenderOptions())
    assert "EXPOSE 80" in rendered.dockerfile_1
    assert "FROM nginx:1.29-alpine" in rendered.dockerfile_1
