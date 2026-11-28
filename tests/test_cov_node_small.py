"""Coverage tests for the remaining docker_file_generator render/detect branches.

New scenarios only: they extend the existing node / generic language suites
without duplicating them, and drive the missed lines of the orchestrator's
target modules through direct calls and tmp_path fixtures.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from docker_file_generator import config as config_module
from docker_file_generator import routing
from docker_file_generator.config import ConfigError, load_config
from docker_file_generator.detection import python_lang as python_lang_module
from docker_file_generator.detection.common import detect_health_endpoint, iter_files, port_from, python_image
from docker_file_generator.detection.python_lang import (
    PythonFacts,
    _detect_app_var,
    _detect_django_static,
    _detect_framework,
    _detect_main_file,
    _detect_package_manager,
    _detect_port,
    _requirements_file,
    detects,
    has_python_files,
)
from docker_file_generator.manifest import REDACTED, build_manifest, manifest_json, redact, write_manifest
from docker_file_generator.render import node_lang, python_dockerfile
from docker_file_generator.render.fpv_lang import (
    _first_match,
    _port,
    detect_clojure,
    detect_elixir,
    detect_haskell,
    elixir_image,
    render_clojure,
    render_elixir,
    render_haskell,
)
from docker_file_generator.render.node_lang import (
    NodeFacts,
    SpaFacts,
    _package_manager_pin,
    detect_node,
    detect_spa,
    is_spa,
    node_image,
    node_image_notes,
    render_node,
    render_spa,
    spa_server_warning,
)
from docker_file_generator.render.postprocess import RenderOptions
from docker_file_generator.render.python_dockerfile import build_dockerfile_1, detect_env_names, detect_localhost_defaults, render_python
from docker_file_generator.render.ruby_lang import detect_ruby, render_ruby, ruby_image
from docker_file_generator.templating import FragmentError, list_fragments, render_fragment


def write(root: Path, name: str, text: str) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_json(root: Path, name: str, payload: object) -> None:
    write(root, name, json.dumps(payload))


# ---------- docker_file_generator.render.node_lang ----------


def test_node_facts_detective_lines_cover_notes_and_warnings() -> None:
    facts = NodeFacts(
        banner_warning="[WARN] Frontend tooling plus server framework found - keeping the Node server template",
        health_note="[PASS] Health: /custom",
        special_tools="ts-node",
        main_file="src/index.ts",
        package_manager="npm",
        post_manager_notes=["[PASS] Private registry: .npmrc via BuildKit secret (not in image)"],
    )
    lines = facts.detective_lines()
    text = "\n".join(lines)
    assert lines[0] == "=== Detective Results ==="
    assert "[WARN] Frontend tooling plus server framework" in text
    assert "[PASS] Health: /custom" in text
    assert "[PASS] Special tools: ts-node" in text
    assert "[PASS] Private registry: .npmrc via BuildKit secret (not in image)" in text


def test_spa_facts_detective_lines(tmp_path: Path) -> None:
    facts = SpaFacts(
        framework="vite-spa",
        port="8080",
        health_path="/healthz",
        package_manager="pnpm",
        notes=["[PASS] nginx.conf: project config shipped as default site"],
        warnings=["Port 80 needs root - master stays root"],
    )
    lines = facts.detective_lines(banner=True)
    text = "\n".join(lines)
    assert lines[0] == "=== Detective Results ==="
    assert "[PASS] Framework: vite-spa (static site -> nginx, not a Node server)" in text
    assert "[PASS] Port: 8080" in text
    assert "[PASS] Health: /healthz (from nginx.conf location)" in text
    assert "[PASS] Package manager: pnpm (full install - build needs devDependencies)" in text
    assert "[PASS] nginx.conf: project config shipped as default site" in text
    assert "[WARN] Port 80 needs root - master stays root" in text
    assert "[PASS] Health: / (static root)" in "\n".join(SpaFacts(health_path="/").detective_lines())


def test_node_image_notes_variants(tmp_path: Path) -> None:
    write(tmp_path, ".nvmrc", "lts/jod\n")
    assert node_image_notes(tmp_path, "node:22-alpine", "from .nvmrc lts/jod") == [
        "[PASS] Node image: node:22-alpine (from .nvmrc lts/jod)",
        "[PASS] Node image: node:22-alpine (from version file)",
    ]
    assert node_image_notes(tmp_path, "node:22-alpine", "from version file") == ["[PASS] Node image: node:22-alpine (from version file)"]
    assert node_image_notes(tmp_path, "node:22-alpine", "from version file", default="node:22-alpine") == []
    assert node_image_notes(tmp_path, "node:22-alpine", "registry default") == ["[PASS] Node image: node:22-alpine (from version file)"]


def test_node_image_version_files(tmp_path: Path) -> None:
    assert node_image(tmp_path) == ("node:20-alpine", "registry default")
    write(tmp_path, ".nvmrc", "18.19.0\n")
    assert node_image(tmp_path) == ("node:18-alpine", "from .nvmrc 18.19.0")
    (tmp_path / ".nvmrc").unlink()
    write(tmp_path, ".nvmrc", "lts/iron\n")
    assert node_image(tmp_path) == ("node:20-alpine", "from .nvmrc lts/iron")
    (tmp_path / ".nvmrc").unlink()
    write(tmp_path, ".nvmrc", "lts/krypton\n")
    assert node_image(tmp_path) == ("node:24-alpine", "from .nvmrc lts/krypton")
    (tmp_path / ".nvmrc").unlink()
    write_json(tmp_path, "package.json", {"name": "svc", "engines": {"node": "20.11.0"}})
    assert node_image(tmp_path) == ("node:20-alpine", "from version file")
    (tmp_path / "package.json").unlink()
    write(tmp_path, ".tool-versions", "nodejs 22.3.1\n")
    assert node_image(tmp_path) == ("node:22-alpine", ".tool-versions")


def test_package_manager_pin_variants(tmp_path: Path) -> None:
    write_json(tmp_path, "package.json", {"name": "svc", "packageManager": "pnpm@9.1.0"})
    assert _package_manager_pin(tmp_path) == ("pnpm@9.1.0", "[PASS] Package manager pin: pnpm@9.1.0 (from packageManager)")
    write_json(tmp_path, "package.json", {"name": "svc", "packageManager": "bun@1.1.0"})
    assert _package_manager_pin(tmp_path) == ("bun@1.1.0", "[PASS] Package manager pin: bun@1.1.0 (from packageManager)")
    write_json(tmp_path, "package.json", {"name": "svc", "packageManager": "npm@10.0.0"})
    assert _package_manager_pin(tmp_path) == ("npm@10.0.0", None)


def test_is_spa_guards(tmp_path: Path) -> None:
    write_json(tmp_path, "package.json", {"name": "svc", "scripts": {"build": "vite build"}, "devDependencies": {"vite": "^5.0.0"}})
    assert is_spa(tmp_path) is False
    write(tmp_path, "index.html", "<html></html>")
    assert is_spa(tmp_path) is True
    write_json(tmp_path, "package.json", {"name": "svc"})
    assert is_spa(tmp_path) is False


def test_spa_server_warning(tmp_path: Path) -> None:
    write_json(tmp_path, "package.json", {"name": "svc", "scripts": {"build": "vite build"}, "devDependencies": {"vite": "^5.0.0"}})
    write(tmp_path, "index.html", "<html></html>")
    write(tmp_path, "src/server.js", "import { createServer } from 'http';\nconst server = createServer(handler);\n")
    assert spa_server_warning(tmp_path) == "Frontend tooling plus server code found - keeping the Node server template"
    write_json(tmp_path, "package.json", {"name": "svc", "scripts": {"build": "vite build"}, "dependencies": {"express": "^4.18.0"}})
    assert spa_server_warning(tmp_path) == "Frontend tooling plus server framework found - keeping the Node server template"


def test_detect_node_defaults_and_guesses(tmp_path: Path) -> None:
    write_json(tmp_path, "package.json", {"name": "svc"})
    facts = detect_node(tmp_path)
    assert facts.language == "node"
    assert facts.framework == "node"
    assert facts.port == "3000"
    assert facts.guessed == ["port", "health"]
    assert facts.main_file == "index.js"
    assert facts.run_cmd == 'CMD ["node", "index.js"]'


def test_detect_node_main_file_candidate(tmp_path: Path) -> None:
    write_json(tmp_path, "package.json", {"name": "svc"})
    write(tmp_path, "src/main.ts", "console.log('hi');\n")
    assert detect_node(tmp_path).main_file == "src/main.ts"


def test_detect_node_skips_excluded_dirs_for_port(tmp_path: Path) -> None:
    write_json(tmp_path, "package.json", {"name": "svc"})
    write(tmp_path, "node_modules/server.js", "app.listen(8080);\n")
    facts = detect_node(tmp_path)
    assert facts.port == "3000"
    assert facts.guessed == ["port", "health"]


def test_detect_node_fastify_keeps_scripts_start(tmp_path: Path) -> None:
    write_json(
        tmp_path,
        "package.json",
        {"name": "svc", "dependencies": {"fastify": "^4.0.0"}, "scripts": {"start": "fastify start --port 3000"}},
    )
    facts = detect_node(tmp_path)
    assert facts.framework == "fastify"
    assert facts.run_cmd == 'CMD ["npm", "start"]'


def test_detect_node_yarn_1_setup(tmp_path: Path) -> None:
    write_json(tmp_path, "package.json", {"name": "svc", "packageManager": "yarn@1.22.19"})
    write(tmp_path, "yarn.lock", "")
    facts = detect_node(tmp_path)
    assert facts.package_manager == "yarn"
    assert facts.install == "RUN npm i -g yarn@1.22.19 && yarn install --frozen-lockfile"


def test_detect_node_deno_variants(tmp_path: Path) -> None:
    write(tmp_path, "deno.json", '{"tasks": {"test": "vitest"}}\n')
    write(tmp_path, "deno.lock", "")
    facts = detect_node(tmp_path)
    assert facts.package_manager == "deno"
    assert facts.deps_copy == "COPY deno.json deno.lock ./"
    assert facts.run_cmd == 'CMD ["deno", "task", "start"]'


def test_detect_node_deno_jsonc_and_package_json(tmp_path: Path) -> None:
    write(tmp_path, "deno.json", '{"tasks": {"start": "deno run --allow-net main.ts"}}\n')
    write(tmp_path, "deno.jsonc", "{}\n")
    write_json(tmp_path, "package.json", {"name": "svc"})
    facts = detect_node(tmp_path)
    assert facts.deps_copy == "COPY deno.json deno.jsonc package.json ./"
    assert facts.run_cmd == 'CMD ["deno", "task", "start"]'


def test_detect_node_deno_main_ts(tmp_path: Path) -> None:
    write(tmp_path, "deno.json", '{"tasks": {"build": "deno bundle"}}\n')
    write(tmp_path, "deno.lock", "")
    write(tmp_path, "main.ts", "Deno.serve(() => new Response('ok'));\n")
    facts = detect_node(tmp_path)
    assert facts.run_cmd == 'CMD ["deno", "run", "--allow-all", "main.ts"]'


def test_detect_node_deno_main_js(tmp_path: Path) -> None:
    write(tmp_path, "deno.json", '{"tasks": {"build": "deno bundle"}}\n')
    write(tmp_path, "deno.lock", "")
    write(tmp_path, "main.js", "console.log('hi');\n")
    facts = detect_node(tmp_path)
    assert facts.run_cmd == 'CMD ["deno", "run", "--allow-all", "main.js"]'


def test_detect_node_deno_main_mod_ts(tmp_path: Path) -> None:
    write(tmp_path, "deno.json", '{"tasks": {"build": "deno bundle"}}\n')
    write(tmp_path, "deno.lock", "")
    write(tmp_path, "mod.ts", "export {};\n")
    facts = detect_node(tmp_path)
    assert facts.run_cmd == 'CMD ["deno", "run", "--allow-all", "mod.ts"]'


def test_detect_node_ts_node_install_per_manager(tmp_path: Path) -> None:
    write_json(
        tmp_path,
        "package.json",
        {"name": "svc", "main": "src/index.ts", "dependencies": {"ts-node": "^10.9.0"}, "packageManager": "pnpm@9.1.0"},
    )
    write(tmp_path, "pnpm-lock.yaml", "")
    write(tmp_path, "src/index.ts", "console.log('hi');\n")
    facts = detect_node(tmp_path)
    assert facts.install == "RUN npm i -g pnpm@9.1.0 && pnpm i --frozen-lockfile"


def test_detect_node_ts_node_install_yarn(tmp_path: Path) -> None:
    write_json(
        tmp_path,
        "package.json",
        {"name": "svc", "main": "src/index.ts", "dependencies": {"ts-node": "^10.9.0"}, "packageManager": "yarn@4.1.0"},
    )
    write(tmp_path, "yarn.lock", "")
    write(tmp_path, "src/index.ts", "console.log('hi');\n")
    facts = detect_node(tmp_path)
    assert facts.install == "RUN corepack enable && corepack prepare yarn@4.1.0 --activate && yarn install --immutable"


def test_detect_node_ts_node_install_bun(tmp_path: Path) -> None:
    write_json(
        tmp_path,
        "package.json",
        {"name": "svc", "main": "src/index.ts", "dependencies": {"ts-node": "^10.9.0"}, "packageManager": "bun@1.1.0"},
    )
    write(tmp_path, "bun.lockb", "")
    write(tmp_path, "src/index.ts", "console.log('hi');\n")
    facts = detect_node(tmp_path)
    assert facts.install == "RUN npm i -g bun@1.1.0 && bun install --frozen-lockfile"


def test_detect_node_ts_node_install_npm_ci(tmp_path: Path) -> None:
    write_json(
        tmp_path,
        "package.json",
        {"name": "svc", "main": "src/index.ts", "dependencies": {"ts-node": "^10.9.0"}},
    )
    write(tmp_path, "package-lock.json", "")
    write(tmp_path, "src/index.ts", "console.log('hi');\n")
    facts = detect_node(tmp_path)
    assert facts.install == "RUN npm ci"


def test_detect_spa_nginx_conf_port_and_health(tmp_path: Path) -> None:
    write_json(tmp_path, "package.json", {"name": "svc", "scripts": {"build": "vite build"}, "devDependencies": {"vite": "^5.0.0"}})
    write(tmp_path, "index.html", "<html></html>")
    write(tmp_path, "nginx.conf", "server {\n  listen 8080;\n  location /api/health { return 200; }\n}\n")
    facts = detect_spa(tmp_path)
    assert facts.port == "8080"
    assert facts.health_path == "/api/health"


def test_detect_spa_yarn_lockfile(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(node_lang, "_package_manager_pin", lambda root: ("yarn@1.22.19", None))
    write_json(
        tmp_path,
        "package.json",
        {"name": "svc", "scripts": {"build": "vite build"}, "devDependencies": {"vite": "^5.0.0"}, "packageManager": "yarn@1.22.19"},
    )
    write(tmp_path, "yarn.lock", "")
    facts = detect_spa(tmp_path)
    assert facts.package_manager == "yarn"
    assert facts.install == "RUN npm i -g yarn@1.22.19 && yarn install --frozen-lockfile"
    assert facts.build == "RUN yarn build"


def test_detect_spa_bun_lockfile(tmp_path: Path) -> None:
    write_json(
        tmp_path,
        "package.json",
        {"name": "svc", "scripts": {"build": "vite build"}, "devDependencies": {"vite": "^5.0.0"}, "packageManager": "bun@1.1.0"},
    )
    write(tmp_path, "bun.lockb", "")
    facts = detect_spa(tmp_path)
    assert facts.package_manager == "bun"
    assert facts.install == "RUN npm i -g bun@1.1.0 && bun install --frozen-lockfile"
    assert facts.build == "RUN bun run build"


def test_detect_spa_nginx_subst_vars(tmp_path: Path) -> None:
    write_json(tmp_path, "package.json", {"name": "svc", "scripts": {"build": "vite build"}, "devDependencies": {"vite": "^5.0.0"}})
    write(tmp_path, "index.html", "<html></html>")
    write(tmp_path, "nginx.conf", "server {\n  listen 8080;\n  location / {\n    proxy_pass http://${BACKEND_HOST}:3000;\n  }\n}\n")
    facts = detect_spa(tmp_path)
    assert facts.subst_args == "ARG BACKEND_HOST\n"
    assert facts.subst_run == "# hadolint ignore=SC2016\nRUN envsubst '${BACKEND_HOST}' < /etc/nginx/conf.d/nginx.conf.template > /etc/nginx/conf.d/default.conf"
    assert facts.apk == "RUN apk add --no-cache wget gettext"
    assert facts.nginx_copy == "COPY nginx.conf /etc/nginx/conf.d/nginx.conf.template"


def test_render_spa_subst_vars(tmp_path: Path) -> None:
    write_json(tmp_path, "package.json", {"name": "svc", "scripts": {"build": "vite build"}, "devDependencies": {"vite": "^5.0.0"}})
    write(tmp_path, "index.html", "<html></html>")
    write(tmp_path, "nginx.conf", "server {\n  listen 8080;\n  location / {\n    proxy_pass http://${BACKEND_HOST}:3000;\n  }\n}\n")
    facts = detect_spa(tmp_path)
    rendered = render_spa(facts, tmp_path, RenderOptions())
    assert "ARG BACKEND_HOST" in rendered.dockerfile_1
    assert "envsubst" in rendered.dockerfile_1
    assert "EXPOSE 8080" in rendered.dockerfile_1


def test_render_node(tmp_path: Path) -> None:
    write_json(tmp_path, "package.json", {"name": "svc"})
    facts = detect_node(tmp_path)
    rendered = render_node(facts, tmp_path, RenderOptions())
    assert rendered.dockerfile_1.startswith("FROM node:20-alpine AS builder")
    assert "EXPOSE 3000" in rendered.dockerfile_1


# ---------- docker_file_generator.render.fpv_lang ----------


def test_elixir_image_and_detection(tmp_path: Path) -> None:
    assert elixir_image(tmp_path) == ("elixir:1.15-alpine", "registry default")
    write(tmp_path, ".tool-versions", "elixir 1.15.7\n")
    assert elixir_image(tmp_path) == ("elixir:1.15-alpine", ".tool-versions")
    write(tmp_path, "mix.exs", "defmodule MyApp.MixProject do\n  def project do\n    [app: :myapp]\n  end\nend\n")
    facts = detect_elixir(tmp_path)
    assert facts.framework == "elixir"
    assert facts.port == "4000"
    assert facts.guessed == ["port", "health"]
    assert facts.release == "myapp"
    assert facts.deps_copy == "COPY mix.exs ./"


def test_detect_elixir_phoenix(tmp_path: Path) -> None:
    write(tmp_path, "mix.exs", "defmodule MyApp.MixProject do\n  def project do\n    [app: :myapp, extra_applications: [:phoenix]]\n  end\nend\n")
    facts = detect_elixir(tmp_path)
    assert facts.framework == "phoenix"
    assert facts.warnings == ["Phoenix needs SECRET_KEY_BASE at runtime or it crashes on boot"]


def test_detect_elixir_render(tmp_path: Path) -> None:
    write(tmp_path, "mix.exs", "defmodule MyApp.MixProject do\n  def project do\n    [app: :myapp]\n  end\nend\n")
    facts = detect_elixir(tmp_path)
    rendered = render_elixir(facts, tmp_path, RenderOptions())
    assert "FROM elixir:1.15-alpine AS builder" in rendered.dockerfile_1
    assert "COPY --from=builder /app/_build/prod/rel/myapp /app" in rendered.dockerfile_1


def test_detect_clojure_frameworks(tmp_path: Path) -> None:
    write(tmp_path, "project.clj", "(defproject myapp.core \"0.1.0\"\n  :dependencies [[ring/ring-core \"1.9.0\"]])\n")
    assert detect_clojure(tmp_path).framework == "ring"
    write(tmp_path, "project.clj", "(defproject myapp.core \"0.1.0\"\n  :dependencies [[luminus \"1.0\"]])\n")
    assert detect_clojure(tmp_path).framework == "luminus"
    (tmp_path / "project.clj").unlink()
    write(tmp_path, "deps.edn", "{:deps {}}\n")
    assert detect_clojure(tmp_path).framework == "clojure"


def test_render_clojure_lein(tmp_path: Path) -> None:
    write(tmp_path, "project.clj", "(defproject myapp.core \"0.1.0\"\n  :dependencies [[org.clojure/clojure \"1.11.1\"]])\n")
    facts = detect_clojure(tmp_path)
    rendered = render_clojure(facts, tmp_path, RenderOptions())
    assert "FROM clojure:temurin-11-lein AS builder" in rendered.dockerfile_1
    assert "RUN lein uberjar" in rendered.dockerfile_1


def test_render_clojure_deps(tmp_path: Path) -> None:
    write(tmp_path, "deps.edn", "{:deps {}}\n")
    facts = detect_clojure(tmp_path)
    rendered = render_clojure(facts, tmp_path, RenderOptions())
    assert "FROM clojure:temurin-11-tools-deps AS builder" in rendered.dockerfile_1


def test_detect_haskell_variants(tmp_path: Path) -> None:
    write(tmp_path, "stack.yaml", "resolver: lts-22.0\n")
    facts = detect_haskell(tmp_path)
    assert facts.build_tool == "stack"
    assert facts.framework == "haskell"
    assert facts.image == "haskell:9.6"
    assert facts.image_note == "[PASS] GHC image: haskell:9.6 (from stack.yaml resolver)"


def test_haskell_image_from_env(tmp_path: Path) -> None:
    write(tmp_path, "stack.yaml", "resolver: lts-22.0\n")
    facts = detect_haskell(tmp_path, haskell_image="haskell:9.8")
    assert facts.image == "haskell:9.8"
    assert facts.image_note == "[PASS] GHC image: haskell:9.8 (from HASKELL_IMAGE env)"


def test_detect_haskell_cabal(tmp_path: Path) -> None:
    write(tmp_path, "myapp.cabal", "cabal-version: 2.4\nexecutable myapp\n")
    facts = detect_haskell(tmp_path)
    assert facts.build_tool == "cabal"
    assert facts.framework == "haskell"
    assert facts.binary == "myapp"


def test_detect_haskell_frameworks(tmp_path: Path) -> None:
    write(tmp_path, "app.cabal", "cabal-version: 2.4\nexecutable app where\n  main = yesod\n")
    assert detect_haskell(tmp_path).framework == "yesod"
    write(tmp_path, "app.cabal", "cabal-version: 2.4\nexecutable app where\n  main = servant\n")
    assert detect_haskell(tmp_path).framework == "servant"
    write(tmp_path, "app.cabal", "cabal-version: 2.4\nexecutable app where\n  main = scotty\n")
    assert detect_haskell(tmp_path).framework == "scotty"


def test_render_haskell_stack(tmp_path: Path) -> None:
    write(tmp_path, "stack.yaml", "resolver: lts-22.0\n")
    facts = detect_haskell(tmp_path)
    rendered = render_haskell(facts, tmp_path, RenderOptions())
    assert "FROM haskell:9.6 AS builder" in rendered.dockerfile_1
    assert "RUN stack build --system-ghc --dependencies-only" in rendered.dockerfile_1


def test_render_haskell_cabal(tmp_path: Path) -> None:
    write(tmp_path, "myapp.cabal", "cabal-version: 2.4\nexecutable myapp\n")
    facts = detect_haskell(tmp_path)
    rendered = render_haskell(facts, tmp_path, RenderOptions())
    assert "FROM haskell:9.4 AS builder" in rendered.dockerfile_1
    assert "RUN cabal update" in rendered.dockerfile_1


def test_fp_v_first_match_and_port(tmp_path: Path) -> None:
    write(tmp_path, "mix.exs", "defmodule M do\n  def start do\n    PORT = 4000\n  end\nend\n")
    assert _first_match(tmp_path, r"PORT|http:", ("*.exs", "*.ex")) != ""
    assert _port(tmp_path, r"PORT|http:", ("*.exs", "*.ex"), "4000", []) == "4000"
    write(tmp_path, "mix.exs", "defmodule M do\nend\n")
    assert _first_match(tmp_path, r"PORT|http:", ("*.exs", "*.ex")) == ""
    assert _port(tmp_path, r"PORT|http:", ("*.exs", "*.ex"), "4000", ["port"]) == "4000"


# ---------- docker_file_generator.render.ruby_lang ----------


def test_ruby_detection_variants(tmp_path: Path) -> None:
    assert ruby_image(tmp_path) == ("ruby:3.2-alpine", "registry default")
    write(tmp_path, "Gemfile", 'source "https://rubygems.org"\nruby "3.3.5"\n')
    assert ruby_image(tmp_path) == ("ruby:3.3-alpine", "Gemfile ruby directive")
    (tmp_path / "Gemfile").unlink()
    write(tmp_path, ".tool-versions", "ruby 3.2.2\n")
    assert ruby_image(tmp_path) == ("ruby:3.2-alpine", ".tool-versions")
    (tmp_path / ".tool-versions").unlink()
    write(tmp_path, ".ruby-version", "ruby-3.1.4\n")
    assert ruby_image(tmp_path) == ("ruby:3.1-alpine", ".ruby-version")


def test_ruby_frameworks(tmp_path: Path) -> None:
    write(tmp_path, "Gemfile", "source 'https://rubygems.org'\ngem 'rails', '~> 7.0'\n")
    assert detect_ruby(tmp_path).framework == "rails"
    write(tmp_path, "Gemfile", "source 'https://rubygems.org'\ngem 'sinatra'\n")
    assert detect_ruby(tmp_path).framework == "sinatra"
    write(tmp_path, "Gemfile", "source 'https://rubygems.org'\ngem 'roda'\n")
    assert detect_ruby(tmp_path).framework == "roda"
    write(tmp_path, "Gemfile", "source 'https://rubygems.org'\ngem 'puma'\n")
    assert detect_ruby(tmp_path).framework == "ruby"


def test_ruby_port_detection(tmp_path: Path) -> None:
    write(tmp_path, "Gemfile", "source 'https://rubygems.org'\n")
    write(tmp_path, "config.ru", "run lambda { |env| };\n")
    facts = detect_ruby(tmp_path)
    assert facts.port == "3000"
    assert "port" in facts.guessed
    write(tmp_path, "app.rb", "PORT = 4000\n")
    facts = detect_ruby(tmp_path)
    assert facts.port == "4000"


def test_ruby_bundler_pin_vendor_and_registry(tmp_path: Path) -> None:
    write(tmp_path, "Gemfile", "source 'https://rubygems.org'\n")
    write(tmp_path, "Gemfile.lock", "BUNDLED WITH\n   1.17.3\n")
    facts = detect_ruby(tmp_path)
    assert facts.bundler_pin == "RUN gem install bundler -v 1.17.3 --no-document"
    assert "[PASS] Bundler pin: 1.17.3 (from Gemfile.lock)" in facts.notes
    (tmp_path / "vendor" / "cache").mkdir(parents=True)
    facts = detect_ruby(tmp_path)
    assert facts.bundle_local == " --local"
    assert "[PASS] Vendored gems: vendor/cache found, installing offline" in facts.notes
    write(tmp_path, ".bundle/config", "")
    facts = detect_ruby(tmp_path)
    assert facts.run_prefix == "RUN --mount=type=secret,id=bundle,target=/app/.bundle/config"
    assert facts.private_registry is True
    assert facts.notes[0] == "[PASS] Private registry: .bundle/config via BuildKit secret (not in image)"


def test_ruby_rails_run_and_precompile(tmp_path: Path) -> None:
    write(tmp_path, "Gemfile", "source 'https://rubygems.org'\ngem 'rails'\n")
    (tmp_path / "app" / "assets").mkdir(parents=True)
    facts = detect_ruby(tmp_path)
    assert facts.framework == "rails"
    assert facts.precompile == "RUN SECRET_KEY_BASE_DUMMY=1 bundle exec rails assets:precompile"
    assert "[PASS] Rails assets: precompile at build" in facts.notes
    assert facts.run_cmd == 'CMD ["ruby", "bin/rails", "server", "-p", "3000", "-b", "0.0.0.0"]'


def test_render_ruby(tmp_path: Path) -> None:
    write(tmp_path, "Gemfile", "source 'https://rubygems.org'\ngem 'puma'\n")
    facts = detect_ruby(tmp_path)
    rendered = render_ruby(facts, tmp_path, RenderOptions())
    assert rendered.dockerfile_1.startswith("FROM ruby:3.2-alpine AS builder")


# ---------- docker_file_generator.detection.common ----------


def test_port_from_unknown_is_empty() -> None:
    assert port_from("no known service port in here") == ""


def test_iter_files_skips_excluded_dirs(tmp_path: Path) -> None:
    write(tmp_path, "app.js", "x = 1;\n")
    (tmp_path / "node_modules").mkdir()
    write(tmp_path, "node_modules/dep.js", "y = 2;\n")
    assert [path.name for path in iter_files(tmp_path, ("*.js",))] == ["app.js"]


def test_detect_health_endpoint_noise_and_override(tmp_path: Path) -> None:
    write(tmp_path, "app.py", "# /health is documented in the README\napp = 1\n")
    assert detect_health_endpoint(tmp_path) == ("/health", True, "framework default (no health route in source)")
    assert detect_health_endpoint(tmp_path, override="/ready") == ("/ready", False, "HEALTH override")


def test_python_image_version_files(tmp_path: Path) -> None:
    assert python_image(tmp_path) == ("python:3.12.4-alpine", False, "registry default")
    write(tmp_path, ".python-version", "3.12.5\n")
    assert python_image(tmp_path) == ("python:3.12-alpine", True, ".python-version")
    (tmp_path / ".python-version").unlink()
    write(tmp_path, "runtime.txt", "python-3.11.9\n")
    assert python_image(tmp_path) == ("python:3.11-alpine", True, "runtime.txt")
    (tmp_path / "runtime.txt").unlink()
    write(tmp_path, ".tool-versions", "python 3.13.1\n")
    assert python_image(tmp_path) == ("python:3.13-alpine", True, ".tool-versions")
    (tmp_path / ".tool-versions").unlink()
    write(tmp_path, "pyproject.toml", '[project]\nrequires-python = ">=3.11"\n')
    assert python_image(tmp_path) == ("python:3.11-alpine", False, "pyproject.toml requires-python")
    (tmp_path / "pyproject.toml").unlink()
    write(tmp_path, "Pipfile", '[requires]\npython_version = "3.9"\n')
    assert python_image(tmp_path) == ("python:3.9-alpine", True, "Pipfile python_version")


# ---------- docker_file_generator.detection.python_lang ----------


def test_python_lang_summary_and_markers(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    facts = PythonFacts()
    assert "special_tools" not in facts.summary()
    assert PythonFacts(special_tools="ddtrace-run").summary()["special_tools"] == "[PASS] Special tools: ddtrace-run"
    monkeypatch.setattr(python_lang_module, "PYTHON_MARKERS", ("requirements/*.txt",))
    assert has_python_files(tmp_path) is False
    (tmp_path / "requirements").mkdir()
    assert has_python_files(tmp_path) is False
    write(tmp_path, "requirements/dev.txt", "fastapi\n")
    assert has_python_files(tmp_path) is True
    assert detects(tmp_path) is True
    assert _requirements_file(tmp_path) == "requirements/dev.txt"


def test_python_lang_framework_detection(tmp_path: Path) -> None:
    write(tmp_path, "app.py", "__pycache__ = 1\nfrom fastapi import FastAPI\n")
    assert _detect_framework(tmp_path)[0] == "fastapi"
    (tmp_path / "app.py").unlink()
    write(tmp_path, "requirements.txt", "django==5.0\n")
    assert _detect_framework(tmp_path) == ("django", "framework marker in source")
    (tmp_path / "requirements.txt").unlink()
    write(tmp_path, "app.py", "from starlette.applications import Starlette\n")
    assert _detect_framework(tmp_path)[0] == "fastapi"


def test_python_lang_main_and_app_var(tmp_path: Path) -> None:
    (tmp_path / "src" / "myapp").mkdir(parents=True)
    write(tmp_path, "src/myapp/main.py", "x = 1\n")
    assert _detect_main_file(tmp_path) == "src/myapp/main.py"
    write(tmp_path, "main.py", "__pycache__ = 1\napp = FastAPI()\n")
    assert _detect_app_var(tmp_path, "main.py") == "app"


def test_python_lang_port_detection(tmp_path: Path) -> None:
    write(tmp_path, "app.py", "# PORT=5001\n")
    assert _detect_port(tmp_path, "fastapi")[0] == "5001"
    write(tmp_path, "app.py", "PORT=18080\n")
    assert _detect_port(tmp_path, "fastapi")[0] == "5001"


def test_python_lang_package_manager_and_django_static(tmp_path: Path) -> None:
    assert _detect_package_manager(tmp_path, "") == "none"
    assert _detect_django_static(tmp_path) == ""
    write(tmp_path, "manage.py", "from django.core.management import execute_from_command_line\n")
    write(tmp_path, "app.py", "x = 1\n")
    assert _detect_django_static(tmp_path) == ""


def test_python_lang_detect_full(tmp_path: Path) -> None:
    write(tmp_path, "requirements.txt", "fastapi\n")
    write(tmp_path, "app.py", "from fastapi import FastAPI\napp = FastAPI()\n")
    facts = python_lang_module.detect_python(tmp_path)
    assert facts.framework == "fastapi"
    assert facts.web_server == "uvicorn"
    assert facts.server_guaranteed is False
    assert facts.package_manager == "pip"


def test_detect_env_names(tmp_path: Path) -> None:
    write(tmp_path, "app.py", "import os\nos.environ['SECRET_TOKEN'] = 'x'\nos.environ['MY_PUBLIC_VAR'] = '1'\n")
    public, secret, all_names = detect_env_names(tmp_path)
    assert public == ["MY_PUBLIC_VAR"]
    assert secret == ["SECRET_TOKEN"]


# ---------- docker_file_generator.render.python_dockerfile ----------


def test_detect_localhost_defaults(tmp_path: Path) -> None:
    write(tmp_path, "app.py", "DATABASE_URL = 'postgres://user:pw@localhost:5432/db'\nAPP_URL = 'http://localhost:3000/api'\n")
    warned, credentials, urls = detect_localhost_defaults(tmp_path, ["DATABASE_URL", "APP_URL"])
    assert warned == ["DATABASE_URL", "APP_URL"]
    assert credentials == ["DATABASE_URL"]
    assert urls["DATABASE_URL"] == "postgres://localhost:5432/db"
    assert urls["APP_URL"] == "http://localhost:3000/api"


def test_insert_before_first_falls_back(tmp_path: Path) -> None:
    assert python_dockerfile._insert_before_first(["FROM scratch"], "USER ", "COPY extra.txt ./") == ["FROM scratch", "COPY extra.txt ./"]


def test_build_dockerfile_uv_nolock(tmp_path: Path) -> None:
    write(tmp_path, "requirements.txt", "fastapi\n")
    result = build_dockerfile_1(PythonFacts(package_manager="uv-nolock", requirements_file="requirements.txt"), RenderOptions(), tmp_path)
    assert "COPY requirements.txt ./" in result.dockerfile_1
    assert "RUN uv pip install --system --no-cache -r requirements.txt" in result.dockerfile_1


def test_build_dockerfile_no_manager(tmp_path: Path) -> None:
    result = build_dockerfile_1(PythonFacts(package_manager="none"), RenderOptions(), tmp_path)
    assert "RUN echo 'WARNING: no requirements.txt or pyproject.toml - runtime image only' >&2" in result.dockerfile_1


def test_build_dockerfile_pip_conf_private_installer(tmp_path: Path) -> None:
    write(tmp_path, "requirements.txt", "fastapi\n")
    write(tmp_path, "pip.conf", "[global]\nindex-url = https://pypi.example.com/simple\n")
    result = build_dockerfile_1(PythonFacts(package_manager="uv-nolock", requirements_file="requirements.txt"), RenderOptions(), tmp_path)
    assert result.warnings
    assert "ignores pip.conf" in result.warnings[0]


def test_build_dockerfile_extra_stopsignal_directives(tmp_path: Path) -> None:
    result = build_dockerfile_1(
        PythonFacts(package_manager="none"),
        RenderOptions(extra_copy="COPY extra.txt ./", stopsignal="SIGTERM", extra_directives="LABEL extra=true"),
        tmp_path,
    )
    assert "COPY extra.txt ." in result.dockerfile_1
    assert "STOPSIGNAL SIGTERM" in result.dockerfile_1
    assert "LABEL extra=true" in result.dockerfile_1


def test_render_python(tmp_path: Path) -> None:
    write(tmp_path, "requirements.txt", "fastapi\n")
    result, facts = render_python(tmp_path)
    assert isinstance(result, object)
    assert "EXPOSE 5001" in result.dockerfile_1


# ---------- docker_file_generator.config ----------


def test_config_yaml_node_values() -> None:
    assert config_module._node_value(yaml.ScalarNode("tag:yaml.org,2002:null", "null")) is None
    assert config_module._node_value(yaml.ScalarNode("tag:yaml.org,2002:bool", "true")) is True
    assert config_module._node_value(yaml.ScalarNode("tag:yaml.org,2002:float", "1.5")) == 1.5
    assert config_module._node_value(yaml.ScalarNode("tag:yaml.org,2002:int", "7")) == 7
    seq = yaml.SequenceNode("tag:yaml.org,2002:seq", [yaml.ScalarNode("tag:yaml.org,2002:int", "5")], None, None, None)
    assert config_module._node_value(seq) == [5]
    assert config_module._node_value(yaml.MappingNode("tag:yaml.org,2002:map", [], None, None, None)) == {}


def test_config_flatten_requires_mapping(tmp_path: Path) -> None:
    with pytest.raises(ConfigError):
        config_module._flatten(yaml.ScalarNode("tag:yaml.org,2002:str", "x"), "", {}, tmp_path)


def test_config_read_yaml_missing_and_empty(tmp_path: Path) -> None:
    assert config_module._read_yaml(tmp_path / "nope.yaml") == ({}, {})
    empty = tmp_path / "empty.yaml"
    empty.write_text("", encoding="utf-8")
    assert config_module._read_yaml(empty) == ({}, {})


def test_config_list_value_joins(tmp_path: Path) -> None:
    write(tmp_path, "dockerfile.yaml", "frameworks:\n  spring:\n    health_paths:\n      - /actuator/health/liveness\n      - /actuator/health\n")
    config = load_config(tmp_path, environ={})
    assert config.get("frameworks.spring.health_paths") == "/actuator/health/liveness\n/actuator/health"


def test_config_coerce_validation_errors(tmp_path: Path) -> None:
    write(tmp_path, "dockerfile.yaml", "defaults:\n  stopsignal: bogus\n")
    with pytest.raises(ConfigError, match="signal must look like"):
        load_config(tmp_path, environ={})
    write(tmp_path, "dockerfile.yaml", 'release_assets:\n  asset_url: "not-a-url"\n')
    with pytest.raises(ConfigError, match="URL must use"):
        load_config(tmp_path, environ={})
    write(tmp_path, "dockerfile.yaml", 'images:\n  node: "node 20"\n')
    with pytest.raises(ConfigError, match="image value must not be empty"):
        load_config(tmp_path, environ={})
    write(tmp_path, "dockerfile.yaml", "defaults:\n  port: 0\n")
    with pytest.raises(ConfigError, match="must be positive"):
        load_config(tmp_path, environ={})


def test_config_reference_section_and_legacy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write(tmp_path, "dockerfile.yaml", 'dockerfile_instruction_reference:\n  ARG:\n    "ARG name=default": 5\ndefaults:\n  port: 8080\n')
    with pytest.raises(ConfigError, match="must be strings"):
        load_config(tmp_path, environ={})
    (tmp_path / "dockerfile.yaml").unlink()
    write(tmp_path, "dockerfile.conf", "justtext\nUNKNOWN=1\nPORT=9000\n")
    config = load_config(tmp_path, environ={})
    assert config.get("defaults.port") == 9000
    assert any("ignored legacy line 1" in warning for warning in config.warnings)
    assert any("ignored unknown legacy key: UNKNOWN" in warning for warning in config.warnings)
    with pytest.raises(ConfigError, match="unknown CLI configuration key"):
        load_config(tmp_path, environ={}, cli_overrides={"bogus.key": 1})


# ---------- docker_file_generator.routing ----------


def test_routing_helpers(tmp_path: Path) -> None:
    route = routing.route(tmp_path)
    assert str(route) == route.renderer
    assert routing.route_cli(tmp_path) == str(route)
    assert isinstance(routing.migrated_languages(), tuple)


def test_routing_empty_plugins(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(routing, "PLUGINS", {})
    monkeypatch.setattr(routing, "_LOADED", True)
    assert routing.route(tmp_path) == routing.Route("legacy", "unknown", "no migrated language plugins registered")


def test_routing_plugin_claim_or_failure(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    class NodeLike:
        name = "node"

        def detects(self, project_dir: Path) -> bool:
            return True

    monkeypatch.setattr(routing, "PLUGINS", {"node": NodeLike()})
    monkeypatch.setattr(routing, "_LOADED", True)
    assert routing.route(tmp_path) == routing.Route("python", "node", "node plugin claims the project")

    class Broken:
        name = "broken"

        def detects(self, project_dir: Path) -> bool:
            raise RuntimeError("boom")

    monkeypatch.setattr(routing, "PLUGINS", {"broken": Broken()})
    monkeypatch.setattr(routing, "_LOADED", True)
    assert routing.route(tmp_path) == routing.Route("legacy", "broken", "plugin detection failed: boom")

    class Nope:
        name = "nope"

        def detects(self, project_dir: Path) -> bool:
            return False

    monkeypatch.setattr(routing, "PLUGINS", {"nope": Nope()})
    monkeypatch.setattr(routing, "_LOADED", True)
    assert routing.route(tmp_path) == routing.Route("legacy", "unknown", "no migrated plugin matched this project")


# ---------- docker_file_generator.templating ----------


def test_templating_fragment_errors(tmp_path: Path) -> None:
    with pytest.raises(FragmentError, match="unknown fragment"):
        render_fragment("missing.j2")
    fragments = tmp_path / "frags"
    fragments.mkdir()
    (fragments / "bad.j2").write_text("RUN echo {{ missing }}\n", encoding="utf-8")
    with pytest.raises(FragmentError, match="bad.j2"):
        render_fragment("bad.j2", template_dir=fragments)


def test_templating_list_fragments(tmp_path: Path) -> None:
    assert list_fragments(tmp_path / "nope") == []
    assert "healthcheck.j2" in list_fragments()


# ---------- docker_file_generator.manifest ----------


def test_manifest_redact_and_write(tmp_path: Path) -> None:
    config = load_config(tmp_path, environ={})
    assert redact("release_assets.asset_url", "https://user:pw@example.com/x") == REDACTED
    assert redact("images.node", "node:20-alpine") == "node:20-alpine"
    target = write_manifest(config, tmp_path / "nested" / "manifest.json")
    assert target.is_file()
    payload = json.loads(manifest_json(build_manifest(config)))
    assert payload["schema"]["version"] == 1
