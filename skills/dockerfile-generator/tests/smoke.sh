#!/usr/bin/env bash
# Self-contained smoke suite for the dockerfile-generator skill.
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="${PYTHON:-python3}"
TMP="$(mktemp -d "${TMPDIR:-/tmp}/dfg-skill-smoke.XXXXXX")"
export PYTHONDONTWRITEBYTECODE=1
export XDG_STATE_HOME="$TMP/state"

# Ignored bytecode caches from earlier runs are not part of the package. Remove
# them so the hygiene checks at the end test this run, not stale state.
find "$ROOT/vendor" -type d -name '__pycache__' -prune -exec rm -rf {} + 2>/dev/null || true
find "$ROOT/vendor" -type f \( -name '*.pyc' -o -name '*.pyo' \) -delete 2>/dev/null || true

PASS=0
FAIL=0
LOG_N=0
LAST_LOG=""

cleanup() {
    if [ "${SMOKE_KEEP:-0}" = "1" ]; then
        printf 'Smoke workspace kept: %s\n' "$TMP"
    else
        rm -rf "$TMP"
    fi
}
trap cleanup EXIT

pass() {
    PASS=$((PASS + 1))
    printf 'ok - %s\n' "$1"
}

fail() {
    FAIL=$((FAIL + 1))
    printf 'not ok - %s\n' "$1"
    shift || true
    if [ "$#" -gt 0 ]; then
        printf '  %s\n' "$*"
    fi
}

run_ok() {
    local name="$1"
    shift
    LOG_N=$((LOG_N + 1))
    LAST_LOG="$TMP/log-$LOG_N.txt"
    if "$@" >"$LAST_LOG" 2>&1; then
        pass "$name"
    else
        fail "$name"
        sed -n '1,120p' "$LAST_LOG" | sed 's/^/    /'
    fi
}

run_fail() {
    local name="$1"
    shift
    LOG_N=$((LOG_N + 1))
    LAST_LOG="$TMP/log-$LOG_N.txt"
    if "$@" >"$LAST_LOG" 2>&1; then
        fail "$name" "command unexpectedly succeeded: $*"
    else
        pass "$name"
    fi
}

run_expect_rc() {
    local want="$1"
    local name="$2"
    shift 2
    LOG_N=$((LOG_N + 1))
    LAST_LOG="$TMP/log-$LOG_N.txt"
    local rc=0
    "$@" >"$LAST_LOG" 2>&1 || rc=$?
    if [ "$rc" -eq "$want" ]; then
        pass "$name"
    else
        fail "$name" "expected exit $want, got $rc"
        sed -n '1,120p' "$LAST_LOG" | sed 's/^/    /'
    fi
}

assert_file() {
    if [ -f "$1" ]; then
        pass "$2"
    else
        fail "$2" "missing file: $1"
    fi
}

assert_any_file() {
    local name="$1"
    shift
    local file
    for file in "$@"; do
        if [ -f "$file" ]; then
            pass "$name"
            return 0
        fi
    done
    fail "$name" "none of these files exist: $*"
}

assert_not_exists() {
    if [ ! -e "$1" ]; then
        pass "$2"
    else
        fail "$2" "unexpected file: $1"
    fi
}

assert_exec() {
    if [ -x "$1" ]; then
        pass "$2"
    else
        fail "$2" "not executable: $1"
    fi
}

assert_contains() {
    if grep -Fq -- "$2" "$1" 2>/dev/null; then
        pass "$3"
    else
        fail "$3" "expected '$2' in $1"
        sed -n '1,80p' "$1" 2>/dev/null | sed 's/^/    /'
    fi
}

assert_not_contains() {
    if grep -Fq -- "$2" "$1" 2>/dev/null; then
        fail "$3" "unexpected '$2' in $1"
    else
        pass "$3"
    fi
}

assert_matches() {
    if grep -Eq -- "$2" "$1" 2>/dev/null; then
        pass "$3"
    else
        fail "$3" "expected pattern '$2' in $1"
        sed -n '1,80p' "$1" 2>/dev/null | sed 's/^/    /'
    fi
}

assert_not_matches() {
    if grep -Eq -- "$2" "$1" 2>/dev/null; then
        fail "$3" "unexpected pattern '$2' in $1"
    else
        pass "$3"
    fi
}

assert_line_before() {
    local file="$1"
    local first="$2"
    local second="$3"
    local label="$4"
    local first_line
    local second_line

    first_line="$(grep -nE -- "$first" "$file" 2>/dev/null | head -n 1 | cut -d: -f1 || true)"
    second_line="$(grep -nE -- "$second" "$file" 2>/dev/null | head -n 1 | cut -d: -f1 || true)"
    if [ -n "$first_line" ] && [ -n "$second_line" ] && [ "$first_line" -lt "$second_line" ]; then
        pass "$label"
    else
        fail "$label" "'$first' (line ${first_line:-missing}) does not precede '$second' (line ${second_line:-missing})"
    fi
}

assert_dockerfile_sane() {
    local file="$1"
    local label="$2"
    local min_from="${3:-2}"
    local from_count

    assert_contains "$file" "FROM " "$label: base image present"
    from_count="$(grep -c '^FROM ' "$file" 2>/dev/null || true)"
    if [ "${from_count:-0}" -ge "$min_from" ]; then
        pass "$label: expected build stages"
    else
        fail "$label: expected build stages" "found ${from_count:-0} FROM line(s), need $min_from"
    fi
    assert_not_matches "$file" '^FROM [^ ]+:latest( |$)' "$label: no latest tag"
    assert_not_matches "$file" '^ADD ' "$label: no ADD instruction"
    assert_matches "$file" '^# docker run --rm ' "$label: run cheat-sheet present"
    assert_not_matches "$file" '^# docker run --rm [^ ]+:1 -p ' "$label: docker run flags precede image"
}

assert_symlink() {
    if [ -L "$1" ]; then
        pass "$2"
    else
        fail "$2" "not a symlink: $1"
    fi
}

assert_not_symlink() {
    if [ ! -L "$1" ]; then
        pass "$2"
    else
        fail "$2" "still a symlink: $1"
    fi
}

make_python() {
    local dir="$1"
    mkdir -p "$dir"
    cat >"$dir/requirements.txt" <<'EOF'
fastapi==0.115.0
uvicorn==0.30.0
EOF
    cat >"$dir/main.py" <<'EOF'
from fastapi import FastAPI

app = FastAPI()


@app.get("/health")
def health():
    return {"ok": True}
EOF
}

make_go() {
    local dir="$1"
    mkdir -p "$dir"
    cat >"$dir/go.mod" <<'EOF'
module example.com/demo

go 1.22
EOF
    cat >"$dir/main.go" <<'EOF'
package main

import (
	"fmt"
	"net/http"
)

func main() {
	http.HandleFunc("/health", func(w http.ResponseWriter, r *http.Request) {
		fmt.Fprint(w, "ok")
	})
	http.ListenAndServe(":8080", nil)
}
EOF
}

make_node() {
    local dir="$1"
    mkdir -p "$dir"
    cat >"$dir/package.json" <<'EOF'
{
  "name": "demo",
  "version": "1.0.0",
  "main": "index.js",
  "dependencies": {
    "express": "^4.19.2"
  }
}
EOF
    cat >"$dir/index.js" <<'EOF'
const express = require('express');
const app = express();
app.get('/health', (req, res) => res.send('ok'));
app.listen(3000);
EOF
}

make_rust() {
    local dir="$1"
    mkdir -p "$dir/src"
    cat >"$dir/Cargo.toml" <<'EOF'
[package]
name = "demo"
version = "0.1.0"
edition = "2021"
EOF
    cat >"$dir/src/main.rs" <<'EOF'
fn main() {
    println!("ok");
}
EOF
}

make_java() {
    local dir="$1"
    mkdir -p "$dir/src/main/java/com/example"
    cat >"$dir/pom.xml" <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 http://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example</groupId>
  <artifactId>demo</artifactId>
  <version>1.0.0</version>
  <properties>
    <maven.compiler.source>17</maven.compiler.source>
    <maven.compiler.target>17</maven.compiler.target>
  </properties>
</project>
EOF
    cat >"$dir/src/main/java/com/example/App.java" <<'EOF'
package com.example;

public class App {
    public static void main(String[] args) {
        System.out.println("ok");
    }
}
EOF
}

make_kotlin() {
    local dir="$1"
    mkdir -p "$dir/src/main/kotlin"
    cat >"$dir/build.gradle.kts" <<'EOF'
plugins {
    kotlin("jvm") version "1.9.24"
}

repositories {
    mavenCentral()
}
EOF
    cat >"$dir/settings.gradle.kts" <<'EOF'
rootProject.name = "demo"
EOF
    cat >"$dir/src/main/kotlin/Main.kt" <<'EOF'
package demo

fun main() {
    println("ok")
}
EOF
}

make_ruby() {
    local dir="$1"
    mkdir -p "$dir"
    cat >"$dir/Gemfile" <<'EOF'
source "https://rubygems.org"

gem "sinatra"
EOF
    cat >"$dir/Gemfile.lock" <<'EOF'
GEM
  remote: https://rubygems.org/
  specs:
    rack (3.0.9)
    sinatra (4.0.0)
      rack (~> 3.0)

PLATFORMS
  ruby

DEPENDENCIES
  sinatra

BUNDLED WITH
   2.5.0
EOF
    cat >"$dir/app.rb" <<'EOF'
require "sinatra"

set :port, 4567
get "/health" do
  "ok"
end
EOF
}

make_csharp() {
    local dir="$1"
    mkdir -p "$dir"
    cat >"$dir/demo.csproj" <<'EOF'
<Project Sdk="Microsoft.NET.Sdk.Web">
  <PropertyGroup>
    <TargetFramework>net8.0</TargetFramework>
  </PropertyGroup>
</Project>
EOF
    cat >"$dir/Program.cs" <<'EOF'
var builder = WebApplication.CreateBuilder(args);
var app = builder.Build();
app.MapGet("/health", () => "ok");
app.Run();
EOF
}

make_php() {
    local dir="$1"
    mkdir -p "$dir"
    cat >"$dir/composer.json" <<'EOF'
{
  "name": "demo/app",
  "require": {
    "php": ">=8.2"
  }
}
EOF
    cat >"$dir/index.php" <<'EOF'
<?php
echo "ok";
EOF
}

make_swift() {
    local dir="$1"
    mkdir -p "$dir/Sources/demo"
    cat >"$dir/Package.swift" <<'EOF'
// swift-tools-version:5.10
import PackageDescription

let package = Package(
    name: "demo",
    targets: [
        .executableTarget(name: "demo")
    ]
)
EOF
    cat >"$dir/Sources/demo/main.swift" <<'EOF'
print("ok")
EOF
}

make_scala() {
    local dir="$1"
    mkdir -p "$dir/src/main/scala"
    cat >"$dir/build.sbt" <<'EOF'
ThisBuild / scalaVersion := "3.3.3"
EOF
    cat >"$dir/src/main/scala/Main.scala" <<'EOF'
object Main extends App {
  println("ok")
}
EOF
}

make_elixir() {
    local dir="$1"
    mkdir -p "$dir/lib"
    cat >"$dir/mix.exs" <<'EOF'
defmodule Demo.MixProject do
  use Mix.Project

  def project do
    [app: :demo, version: "0.1.0"]
  end
end
EOF
    printf '%%{}\n' >"$dir/mix.lock"
    cat >"$dir/lib/demo.ex" <<'EOF'
defmodule Demo do
end
EOF
}

make_clojure() {
    local dir="$1"
    mkdir -p "$dir/src"
    cat >"$dir/deps.edn" <<'EOF'
{:deps {org.clojure/clojure {:mvn/version "1.11.1"}}}
EOF
    cat >"$dir/src/core.clj" <<'EOF'
(ns core)
(println "ok")
EOF
}

make_haskell() {
    local dir="$1"
    mkdir -p "$dir/app"
    cat >"$dir/demo.cabal" <<'EOF'
cabal-version: 3.0
name: demo
version: 0.1.0

executable demo
  main-is: Main.hs
  build-depends: base
EOF
    cat >"$dir/app/Main.hs" <<'EOF'
main :: IO ()
main = putStrLn "ok"
EOF
}

make_python_env() {
    local dir="$1"
    make_python "$dir"
    cat >"$dir/main.py" <<'EOF'
import os

from fastapi import FastAPI

app = FastAPI()
API_KEY = os.environ.get("API_KEY")


@app.get("/health")
def health():
    return {"ok": True}
EOF
}

make_spa() {
    local dir="$1"
    mkdir -p "$dir/src"
    cat >"$dir/package.json" <<'EOF'
{
  "name": "demo-spa",
  "version": "1.0.0",
  "scripts": {
    "build": "vite build"
  },
  "dependencies": {
    "vue": "^3.4.0"
  },
  "devDependencies": {
    "vite": "^5.0.0"
  }
}
EOF
    cat >"$dir/vite.config.js" <<'EOF'
import { defineConfig } from "vite";

export default defineConfig({});
EOF
    cat >"$dir/index.html" <<'EOF'
<div id="app"></div>
EOF
    cat >"$dir/src/main.js" <<'EOF'
console.log("ok");
EOF
}

printf '# dockerfile-generator smoke suite\n'
printf 'skill: %s\n' "$ROOT"

# ---------------------------------------------------------------------------
# Static checks
# ---------------------------------------------------------------------------

if [ -f "$ROOT/SKILL.md" ]; then
    pass "SKILL.md exists"
else
    fail "SKILL.md exists"
fi
assert_file "$ROOT/README.md" "README.md exists"
assert_file "$ROOT/LICENSE" "LICENSE exists"
assert_file "$ROOT/NOTICE" "NOTICE exists"
assert_file "$ROOT/requirements.txt" "requirements.txt exists"
assert_file "$ROOT/Makefile" "Makefile exists"
assert_file "$ROOT/scripts/verify.sh" "verification script exists"
assert_file "$ROOT/vendor/create-dockerfile.sh" "vendored wrapper exists"
assert_file "$ROOT/vendor/bash-renderer/create-dockerfile-legacy.sh" "vendored legacy renderer exists"
assert_file "$ROOT/vendor/config/defaults.yaml" "vendored defaults exist"
assert_file "$ROOT/vendor/UPSTREAM.txt" "vendor provenance exists"
assert_exec "$ROOT/scripts/generate.sh" "generate.sh is executable"
assert_exec "$ROOT/scripts/install.sh" "install.sh is executable"
assert_exec "$ROOT/tests/smoke.sh" "smoke.sh is executable"

FRONTMATTER_OK=0
if command -v "$PYTHON" >/dev/null 2>&1; then
    if "$PYTHON" - "$ROOT/SKILL.md" <<'PY'
import sys

import yaml

path = sys.argv[1]
text = open(path, encoding="utf-8").read()
if not text.startswith("---\n"):
    raise SystemExit("SKILL.md must start with YAML frontmatter")
parts = text.split("---\n", 2)
if len(parts) != 3:
    raise SystemExit("unterminated YAML frontmatter")
data = yaml.safe_load(parts[1])
if not isinstance(data, dict):
    raise SystemExit("frontmatter is not a mapping")
if data.get("name") != "dockerfile-generator":
    raise SystemExit(f"unexpected name: {data.get('name')!r}")
description = data.get("description", "")
if not isinstance(description, str) or not description.strip():
    raise SystemExit("description is required")
if len(description) > 1024:
    raise SystemExit("description is longer than 1024 characters")
if data.get("license") != "MIT":
    raise SystemExit("license must be MIT")
metadata = data.get("metadata") or {}
if metadata.get("upstream") != "https://github.com/rafaabou/docker-file-generator":
    raise SystemExit("unexpected upstream repository")
if metadata.get("upstream-version") != "0.1.0":
    raise SystemExit("unexpected upstream version")
if not parts[2].strip():
    raise SystemExit("SKILL.md body is empty")
PY
    then
        FRONTMATTER_OK=1
        pass "SKILL.md frontmatter is valid"
    else
        fail "SKILL.md frontmatter is valid"
    fi
else
    fail "SKILL.md frontmatter is valid" "python3 is not available"
fi

SYNTAX_OK=0
while IFS= read -r script; do
    if ! bash -n "$script"; then
        SYNTAX_OK=1
    fi
done < <(find "$ROOT" -type f -name '*.sh' | sort)
if [ "$SYNTAX_OK" -eq 0 ]; then
    pass "all shell scripts parse with bash -n"
else
    fail "all shell scripts parse with bash -n"
fi

if command -v "$PYTHON" >/dev/null 2>&1; then
    if "$PYTHON" - "$ROOT/vendor" <<'PY'
import ast
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
for path in sorted(root.rglob("*.py")):
    ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
PY
    then
        pass "all vendored Python files parse"
    else
        fail "all vendored Python files parse"
    fi
else
    fail "all vendored Python files parse" "python3 is not available"
fi

if command -v "$PYTHON" >/dev/null 2>&1; then
    run_ok "vendored package imports" env PYTHONPATH="$ROOT/vendor" "$PYTHON" -m docker_file_generator --help
    run_ok "version metadata is consistent" "$PYTHON" - "$ROOT" <<'PY'
import pathlib
import re
import sys

import yaml

root = pathlib.Path(sys.argv[1])
skill = yaml.safe_load(root.joinpath("SKILL.md").read_text(encoding="utf-8").split("---", 2)[1])
metadata = skill.get("metadata") or {}
version = metadata.get("version")

generate = root.joinpath("scripts/generate.sh").read_text(encoding="utf-8")
installer = root.joinpath("scripts/install.sh").read_text(encoding="utf-8")
upstream = root.joinpath("vendor/UPSTREAM.txt").read_text(encoding="utf-8")

def value(text, name):
    match = re.search(rf'^{re.escape(name)}="([^"]+)"', text, re.MULTILINE)
    if not match:
        raise SystemExit(f"missing {name}")
    return match.group(1)

if not version:
    raise SystemExit("SKILL.md metadata.version is missing")
if value(generate, "SKILL_VERSION") != version:
    raise SystemExit("generate.sh SKILL_VERSION does not match SKILL.md")
if value(installer, "SKILL_VERSION") != version:
    raise SystemExit("install.sh SKILL_VERSION does not match SKILL.md")
if "https://github.com/rafaabou/docker-file-generator" not in upstream:
    raise SystemExit("vendor/UPSTREAM.txt source is missing")
if "Content-SHA256:" not in upstream:
    raise SystemExit("vendor/UPSTREAM.txt content hash is missing")
PY
else
    fail "vendored package imports" "python3 is not available"
    fail "version metadata is consistent" "python3 is not available"
fi

if [ "$FRONTMATTER_OK" -eq 1 ]; then
    run_ok "generate.sh --help" bash "$ROOT/scripts/generate.sh" --help
    run_ok "generate.sh --version" bash "$ROOT/scripts/generate.sh" --version
    assert_contains "$LAST_LOG" "1.2.0" "generate.sh reports the current version"
    assert_contains "$LAST_LOG" "upstream 0.1.0" "generate.sh reports the upstream version"
    run_ok "generate.sh --check-deps" bash "$ROOT/scripts/generate.sh" --check-deps
    assert_contains "$LAST_LOG" "[OK] python3" "check-deps reports the Python version"
    run_ok "generate.sh --upstream-help" bash "$ROOT/scripts/generate.sh" --upstream-help
fi

run_ok "install.sh --list" bash "$ROOT/scripts/install.sh" --list
assert_contains "$LAST_LOG" "claude" "installer list includes Claude Code"
assert_contains "$LAST_LOG" "copilot" "installer list includes GitHub Copilot"
assert_contains "$LAST_LOG" "antigravity" "installer list includes Antigravity"
assert_contains "$LAST_LOG" "devin" "installer list includes Devin Desktop"
assert_contains "$LAST_LOG" "kiro" "installer list includes Kiro"

# ---------------------------------------------------------------------------
# Language fixtures
# ---------------------------------------------------------------------------

PY_FIX="$TMP/fixtures/python"
make_python "$PY_FIX"
run_ok "python: Dockerfile-1 generation" bash "$ROOT/scripts/generate.sh" \
    --project "$PY_FIX" --no-dockerfile-2 --fast
assert_file "$PY_FIX/Dockerfile-1" "python: Dockerfile-1 written"
assert_any_file "python: dockerignore written" "$PY_FIX/.dockerignore" "$PY_FIX/.dockerignore-1"
assert_contains "$PY_FIX/Dockerfile-1" "FROM python" "python: Python base image selected"
assert_contains "$PY_FIX/Dockerfile-1" "USER " "python: runs as a non-root user"
assert_dockerfile_sane "$PY_FIX/Dockerfile-1" "python"
assert_matches "$PY_FIX/Dockerfile-1" '^# docker run --rm -p [0-9]+:[0-9]+ ' "python: run flags precede image"
assert_contains "$PY_FIX/.dockerignore-1" ".git" "python: dockerignore excludes .git"
assert_contains "$PY_FIX/.dockerignore-1" "Dockerfile-1" "python: dockerignore excludes Dockerfile-1"
assert_not_exists "$PY_FIX/Dockerfile-2" "python: --no-dockerfile-2 omits Dockerfile-2"

# The cheat-sheet must put -e and -p before the image for env-using apps.
ENV_FIX="$TMP/fixtures/python-env"
make_python_env "$ENV_FIX"
run_ok "python env: Dockerfile-1 generation" bash "$ROOT/scripts/generate.sh" \
    --project "$ENV_FIX" --no-dockerfile-2 --fast
assert_contains "$ENV_FIX/Dockerfile-1" "#  -e API_KEY=..." "python env: -e cheat-sheet line"
assert_line_before "$ENV_FIX/Dockerfile-1" '^#  -e API_KEY=' '^#   -p ' \
    "python env: -e precedes -p"
assert_line_before "$ENV_FIX/Dockerfile-1" '^#   -p ' '^#   python-env:1' \
    "python env: -p precedes image"
assert_not_matches "$ENV_FIX/Dockerfile-1" '^# docker run --rm [^ ]+:1 ' \
    "python env: image is not before flags"

ENV_LEGACY_FIX="$TMP/fixtures/python-env-legacy"
make_python_env "$ENV_LEGACY_FIX"
run_ok "legacy env: compose generation" bash "$ROOT/scripts/generate.sh" \
    --project "$ENV_LEGACY_FIX" --compose --fast
assert_line_before "$ENV_LEGACY_FIX/Dockerfile-1" '^#  -e API_KEY=' '^#   -p ' \
    "legacy env: -e precedes -p"
assert_line_before "$ENV_LEGACY_FIX/Dockerfile-1" '^#   -p ' '^#   python-env-legacy:1' \
    "legacy env: -p precedes image"
assert_not_matches "$ENV_LEGACY_FIX/Dockerfile-1" '^# docker run --rm [^ ]+:1 ' \
    "legacy env: image is not before flags"

GO_FIX="$TMP/fixtures/go"
make_go "$GO_FIX"
run_ok "go: Dockerfile-1 generation" bash "$ROOT/scripts/generate.sh" \
    --project "$GO_FIX" --no-dockerfile-2 --fast
assert_file "$GO_FIX/Dockerfile-1" "go: Dockerfile-1 written"
assert_contains "$GO_FIX/Dockerfile-1" "FROM golang" "go: Go builder image selected"
assert_contains "$GO_FIX/Dockerfile-1" "USER " "go: runs as a non-root user"
assert_dockerfile_sane "$GO_FIX/Dockerfile-1" "go"

NODE_FIX="$TMP/fixtures/node"
make_node "$NODE_FIX"
run_ok "node: Dockerfile-1 generation" bash "$ROOT/scripts/generate.sh" \
    --project "$NODE_FIX" --no-dockerfile-2 --fast
assert_file "$NODE_FIX/Dockerfile-1" "node: Dockerfile-1 written"
assert_contains "$NODE_FIX/Dockerfile-1" "FROM node" "node: Node base image selected"
assert_contains "$NODE_FIX/Dockerfile-1" "USER " "node: runs as a non-root user"
assert_dockerfile_sane "$NODE_FIX/Dockerfile-1" "node"

RUST_FIX="$TMP/fixtures/rust"
make_rust "$RUST_FIX"
run_ok "rust: Dockerfile-1 generation" bash "$ROOT/scripts/generate.sh" \
    --project "$RUST_FIX" --no-dockerfile-2 --fast
assert_file "$RUST_FIX/Dockerfile-1" "rust: Dockerfile-1 written"
assert_contains "$RUST_FIX/Dockerfile-1" "FROM rust" "rust: Rust builder image selected"
assert_contains "$RUST_FIX/Dockerfile-1" "USER " "rust: runs as a non-root user"
assert_dockerfile_sane "$RUST_FIX/Dockerfile-1" "rust"

JAVA_FIX="$TMP/fixtures/java"
make_java "$JAVA_FIX"
run_ok "java: Dockerfile-1 generation" bash "$ROOT/scripts/generate.sh" \
    --project "$JAVA_FIX" --no-dockerfile-2 --fast
assert_file "$JAVA_FIX/Dockerfile-1" "java: Dockerfile-1 written"
assert_contains "$JAVA_FIX/Dockerfile-1" "FROM " "java: a base image is selected"
assert_contains "$JAVA_FIX/Dockerfile-1" "USER " "java: runs as a non-root user"
assert_dockerfile_sane "$JAVA_FIX/Dockerfile-1" "java"

KOTLIN_FIX="$TMP/fixtures/kotlin"
make_kotlin "$KOTLIN_FIX"
run_ok "kotlin: Dockerfile-1 generation" bash "$ROOT/scripts/generate.sh" \
    --project "$KOTLIN_FIX" --no-dockerfile-2 --fast
assert_file "$KOTLIN_FIX/Dockerfile-1" "kotlin: Dockerfile-1 written"
assert_contains "$KOTLIN_FIX/Dockerfile-1" "FROM gradle" "kotlin: Gradle builder selected"
assert_contains "$KOTLIN_FIX/Dockerfile-1" "USER " "kotlin: runs as a non-root user"
assert_dockerfile_sane "$KOTLIN_FIX/Dockerfile-1" "kotlin"

RUBY_FIX="$TMP/fixtures/ruby"
make_ruby "$RUBY_FIX"
run_ok "ruby: Dockerfile-1 generation" bash "$ROOT/scripts/generate.sh" \
    --project "$RUBY_FIX" --no-dockerfile-2 --fast
assert_file "$RUBY_FIX/Dockerfile-1" "ruby: Dockerfile-1 written"
assert_contains "$RUBY_FIX/Dockerfile-1" "FROM ruby" "ruby: Ruby base image selected"
assert_contains "$RUBY_FIX/Dockerfile-1" "USER " "ruby: runs as a non-root user"
assert_dockerfile_sane "$RUBY_FIX/Dockerfile-1" "ruby"

CSHARP_FIX="$TMP/fixtures/csharp"
make_csharp "$CSHARP_FIX"
run_ok "csharp: Dockerfile-1 generation" bash "$ROOT/scripts/generate.sh" \
    --project "$CSHARP_FIX" --no-dockerfile-2 --fast
assert_file "$CSHARP_FIX/Dockerfile-1" "csharp: Dockerfile-1 written"
assert_contains "$CSHARP_FIX/Dockerfile-1" "FROM mcr.microsoft.com/dotnet/sdk" "csharp: .NET SDK builder selected"
assert_contains "$CSHARP_FIX/Dockerfile-1" "USER " "csharp: runs as a non-root user"
assert_dockerfile_sane "$CSHARP_FIX/Dockerfile-1" "csharp"

PHP_FIX="$TMP/fixtures/php"
make_php "$PHP_FIX"
run_ok "php: Dockerfile-1 generation" bash "$ROOT/scripts/generate.sh" \
    --project "$PHP_FIX" --no-dockerfile-2 --fast
assert_file "$PHP_FIX/Dockerfile-1" "php: Dockerfile-1 written"
assert_contains "$PHP_FIX/Dockerfile-1" "FROM php" "php: PHP base image selected"
assert_contains "$PHP_FIX/Dockerfile-1" "USER " "php: runs as a non-root user"
assert_dockerfile_sane "$PHP_FIX/Dockerfile-1" "php" 1

SWIFT_FIX="$TMP/fixtures/swift"
make_swift "$SWIFT_FIX"
run_ok "swift: Dockerfile-1 generation" bash "$ROOT/scripts/generate.sh" \
    --project "$SWIFT_FIX" --no-dockerfile-2 --fast
assert_file "$SWIFT_FIX/Dockerfile-1" "swift: Dockerfile-1 written"
assert_contains "$SWIFT_FIX/Dockerfile-1" "FROM swift" "swift: Swift base image selected"
assert_contains "$SWIFT_FIX/Dockerfile-1" "USER " "swift: runs as a non-root user"
assert_dockerfile_sane "$SWIFT_FIX/Dockerfile-1" "swift"

SCALA_FIX="$TMP/fixtures/scala"
make_scala "$SCALA_FIX"
run_ok "scala: Dockerfile-1 generation" bash "$ROOT/scripts/generate.sh" \
    --project "$SCALA_FIX" --no-dockerfile-2 --fast
assert_file "$SCALA_FIX/Dockerfile-1" "scala: Dockerfile-1 written"
assert_contains "$SCALA_FIX/Dockerfile-1" "FROM eclipse-temurin" "scala: JVM runtime selected"
assert_contains "$SCALA_FIX/Dockerfile-1" "USER " "scala: runs as a non-root user"
assert_dockerfile_sane "$SCALA_FIX/Dockerfile-1" "scala"

ELIXIR_FIX="$TMP/fixtures/elixir"
make_elixir "$ELIXIR_FIX"
run_ok "elixir: Dockerfile-1 generation" bash "$ROOT/scripts/generate.sh" \
    --project "$ELIXIR_FIX" --no-dockerfile-2 --fast
assert_file "$ELIXIR_FIX/Dockerfile-1" "elixir: Dockerfile-1 written"
assert_contains "$ELIXIR_FIX/Dockerfile-1" "FROM elixir" "elixir: Elixir builder selected"
assert_contains "$ELIXIR_FIX/Dockerfile-1" "USER " "elixir: runs as a non-root user"
assert_dockerfile_sane "$ELIXIR_FIX/Dockerfile-1" "elixir"

CLOJURE_FIX="$TMP/fixtures/clojure"
make_clojure "$CLOJURE_FIX"
run_ok "clojure: Dockerfile-1 generation" bash "$ROOT/scripts/generate.sh" \
    --project "$CLOJURE_FIX" --no-dockerfile-2 --fast
assert_file "$CLOJURE_FIX/Dockerfile-1" "clojure: Dockerfile-1 written"
assert_contains "$CLOJURE_FIX/Dockerfile-1" "FROM clojure" "clojure: Clojure builder selected"
assert_contains "$CLOJURE_FIX/Dockerfile-1" "USER " "clojure: runs as a non-root user"
assert_dockerfile_sane "$CLOJURE_FIX/Dockerfile-1" "clojure"

HASKELL_FIX="$TMP/fixtures/haskell"
make_haskell "$HASKELL_FIX"
run_ok "haskell: Dockerfile-1 generation" bash "$ROOT/scripts/generate.sh" \
    --project "$HASKELL_FIX" --no-dockerfile-2 --fast
assert_file "$HASKELL_FIX/Dockerfile-1" "haskell: Dockerfile-1 written"
assert_contains "$HASKELL_FIX/Dockerfile-1" "FROM haskell" "haskell: Haskell base image selected"
assert_contains "$HASKELL_FIX/Dockerfile-1" "USER " "haskell: runs as a non-root user"
assert_dockerfile_sane "$HASKELL_FIX/Dockerfile-1" "haskell"

SPA_FIX="$TMP/fixtures/spa"
make_spa "$SPA_FIX"
run_ok "spa: Dockerfile-1 generation" bash "$ROOT/scripts/generate.sh" \
    --project "$SPA_FIX" --no-dockerfile-2 --fast
assert_file "$SPA_FIX/Dockerfile-1" "spa: Dockerfile-1 written"
assert_contains "$SPA_FIX/Dockerfile-1" "FROM nginx" "spa: nginx runtime selected"
assert_dockerfile_sane "$SPA_FIX/Dockerfile-1" "spa"

# ---------------------------------------------------------------------------
# Configuration and monorepo modes
# ---------------------------------------------------------------------------

CONFIG_FIX="$TMP/fixtures/config"
make_python "$CONFIG_FIX"
cat >"$CONFIG_FIX/custom.yaml" <<'EOF'
defaults:
  port: 9999
EOF
run_ok "config print without writing" bash "$ROOT/scripts/generate.sh" \
    --project "$CONFIG_FIX" --no-dockerfile-2 --fast \
    --config custom.yaml --print-config
assert_contains "$LAST_LOG" '9999' "config override reaches resolved output"
assert_not_exists "$CONFIG_FIX/Dockerfile-1" "config print writes no Dockerfile-1"

run_ok "environment overrides reach resolved config" env PORT=7777 HEALTH=/ready \
    bash "$ROOT/scripts/generate.sh" --project "$CONFIG_FIX" \
    --no-dockerfile-2 --fast --print-config
assert_contains "$LAST_LOG" '7777' "PORT override reaches resolved output"
assert_contains "$LAST_LOG" '/ready' "HEALTH override reaches resolved output"

run_ok "explain prints one resolved option" bash "$ROOT/scripts/generate.sh" \
    --project "$CONFIG_FIX" --no-dockerfile-2 --fast --explain defaults.port
assert_contains "$LAST_LOG" "defaults.port" "explain names the requested option"

INIT_FIX="$TMP/fixtures/init"
make_python "$INIT_FIX"
run_ok "init writes a starter config" bash "$ROOT/scripts/generate.sh" \
    --project "$INIT_FIX" --no-dockerfile-2 --fast --init
assert_file "$INIT_FIX/dockerfile.conf" "init writes dockerfile.conf"
assert_contains "$INIT_FIX/dockerfile.conf" "PORT=" "init config contains PORT"

BAD_CONFIG_FIX="$TMP/fixtures/badconfig"
make_python "$BAD_CONFIG_FIX"
cat >"$BAD_CONFIG_FIX/dockerfile.yaml" <<'EOF'
defaults:
  not_a_real_setting: 1
EOF
run_fail "invalid config is rejected" bash "$ROOT/scripts/generate.sh" \
    --project "$BAD_CONFIG_FIX" --no-dockerfile-2 --fast --validate-config
assert_contains "$LAST_LOG" "not_a_real_setting" "invalid config error names the key"
run_ok "no-config ignores an invalid config" bash "$ROOT/scripts/generate.sh" \
    --project "$BAD_CONFIG_FIX" --no-dockerfile-2 --fast --no-config --validate-config

MONO_FIX="$TMP/fixtures/mono"
mkdir -p "$MONO_FIX/frontend" "$MONO_FIX/backend"
make_node "$MONO_FIX/frontend"
make_python "$MONO_FIX/backend"
run_ok "monorepo --all" bash "$ROOT/scripts/generate.sh" \
    --project "$MONO_FIX" --all --fast
assert_file "$MONO_FIX/frontend.Dockerfile-1" "monorepo: frontend Dockerfile written"
assert_file "$MONO_FIX/backend.Dockerfile-1" "monorepo: backend Dockerfile written"
assert_file "$MONO_FIX/frontend.dockerignore-1" "monorepo: frontend dockerignore written"
assert_file "$MONO_FIX/backend.dockerignore-1" "monorepo: backend dockerignore written"
assert_matches "$MONO_FIX/backend.Dockerfile-1" '^# docker run --rm -p [0-9]+:[0-9]+ ' \
    "monorepo: legacy run flags precede image"
assert_matches "$MONO_FIX/frontend.Dockerfile-1" '^# docker run --rm -p [0-9]+:[0-9]+ ' \
    "monorepo: legacy SPA run flags precede image"

printf '\n# monorepo hand edit\n' >>"$MONO_FIX/frontend.Dockerfile-1"
run_ok "monorepo regeneration with backup" bash "$ROOT/scripts/generate.sh" \
    --project "$MONO_FIX" --all --fast
MONO_BACKUP_DIR="$(sed -n 's/^\[dockerfile-generator\] backup: //p' "$LAST_LOG" | head -n 1)"
assert_file "$MONO_BACKUP_DIR/frontend.Dockerfile-1" "monorepo backup includes frontend Dockerfile"
assert_contains "$MONO_BACKUP_DIR/frontend.Dockerfile-1" "# monorepo hand edit" \
    "monorepo backup preserves the hand edit"
assert_not_contains "$MONO_FIX/frontend.Dockerfile-1" "# monorepo hand edit" \
    "monorepo regeneration rewrites the generated file"

run_fail "monorepo --all rejects --compose" bash "$ROOT/scripts/generate.sh" \
    --project "$MONO_FIX" --all --compose --fast
assert_contains "$LAST_LOG" "cannot be combined" "monorepo compose conflict is clear"

# ---------------------------------------------------------------------------
# Modes and path handling
# ---------------------------------------------------------------------------

DRY_FIX="$TMP/fixtures/dryrun"
make_python "$DRY_FIX"
run_ok "dry-run succeeds" bash "$ROOT/scripts/generate.sh" \
    --project "$DRY_FIX" --no-dockerfile-2 --fast --dry-run
assert_not_exists "$DRY_FIX/Dockerfile-1" "dry-run writes no Dockerfile-1"
assert_not_exists "$DRY_FIX/Dockerfile-2" "dry-run writes no Dockerfile-2"

run_ok "check existing Dockerfile-1" bash "$ROOT/scripts/generate.sh" \
    --project "$PY_FIX" --check
assert_contains "$LAST_LOG" "PASS" "check reports PASS"

COMPOSE_FIX="$TMP/fixtures/compose"
make_node "$COMPOSE_FIX"
run_ok "compose generation" bash "$ROOT/scripts/generate.sh" \
    --project "$COMPOSE_FIX" --compose --fast
assert_file "$COMPOSE_FIX/compose.yaml" "compose: compose.yaml written"
assert_file "$COMPOSE_FIX/Dockerfile-1" "compose: Dockerfile-1 written"

SPACE_FIX="$TMP/fixtures/space project"
make_python "$SPACE_FIX"
run_ok "path with spaces" bash "$ROOT/scripts/generate.sh" \
    --project "$SPACE_FIX" --no-dockerfile-2 --fast
assert_file "$SPACE_FIX/Dockerfile-1" "path with spaces: Dockerfile-1 written"

run_ok "double-dash project path" bash "$ROOT/scripts/generate.sh" \
    -- "$SPACE_FIX" --no-dockerfile-2 --fast --dry-run
assert_contains "$LAST_LOG" "PASS" "double-dash project path reports PASS"

run_fail "double-dash missing project rejected" bash "$ROOT/scripts/generate.sh" \
    -- "$TMP/fixtures/does-not-exist" --dry-run
assert_contains "$LAST_LOG" "not a directory" "double-dash missing project error is clear"

run_fail "missing project rejected" bash "$ROOT/scripts/generate.sh" \
    --project "$TMP/fixtures/does-not-exist" --dry-run
assert_contains "$LAST_LOG" "not a directory" "missing project error is clear"

run_fail "check and dry-run rejected" bash "$ROOT/scripts/generate.sh" \
    --project "$PY_FIX" --check --dry-run
assert_contains "$LAST_LOG" "cannot be used together" "check/dry-run conflict is clear"

run_fail "multiple project arguments rejected" bash "$ROOT/scripts/generate.sh" \
    --project "$PY_FIX" "$GO_FIX" --dry-run
assert_contains "$LAST_LOG" "unexpected argument" "multiple project error is clear"

run_fail "multiple positional projects after -- rejected" bash "$ROOT/scripts/generate.sh" \
    -- --dry-run "$PY_FIX" "$GO_FIX"
assert_contains "$LAST_LOG" "unexpected argument" "double-dash multiple project error is clear"

run_ok "DOCKERFILE_GENERATOR_HOME override" env DOCKERFILE_GENERATOR_HOME="$ROOT/vendor" \
    bash "$ROOT/scripts/generate.sh" --project "$PY_FIX" --no-dockerfile-2 --fast --dry-run

# Existing generated files are backed up before a rewrite.
BACKUP_FIX="$TMP/fixtures/backup"
make_python "$BACKUP_FIX"
run_ok "backup fixture generation" bash "$ROOT/scripts/generate.sh" \
    --project "$BACKUP_FIX" --no-dockerfile-2 --fast
printf '\n# hand edit kept by backup\n' >>"$BACKUP_FIX/Dockerfile-1"
run_ok "regeneration with backup" bash "$ROOT/scripts/generate.sh" \
    --project "$BACKUP_FIX" --no-dockerfile-2 --fast
assert_contains "$LAST_LOG" "backup:" "regeneration reports the backup path"
BACKUP_DIR="$(sed -n 's/^\[dockerfile-generator\] backup: //p' "$LAST_LOG" | head -n 1)"
BACKUP_FILE="$BACKUP_DIR/Dockerfile-1"
assert_file "$BACKUP_FILE" "backup file written"
assert_contains "$BACKUP_FILE" "# hand edit kept by backup" "backup preserves the hand edit"
assert_not_contains "$BACKUP_FIX/Dockerfile-1" "# hand edit kept by backup" "regeneration rewrites the generated file"

run_fail "no-clobber refuses to overwrite" bash "$ROOT/scripts/generate.sh" \
    --project "$BACKUP_FIX" --no-dockerfile-2 --fast --no-clobber
assert_contains "$LAST_LOG" "refusing to overwrite" "no-clobber error is clear"
run_ok "no-clobber allows dry-run" bash "$ROOT/scripts/generate.sh" \
    --project "$BACKUP_FIX" --no-dockerfile-2 --fast --no-clobber --dry-run

BACKUP_FILES_BEFORE="$(find "$XDG_STATE_HOME/dockerfile-generator/backups" -type f 2>/dev/null | wc -l)"
run_ok "regeneration with --no-backup" bash "$ROOT/scripts/generate.sh" \
    --project "$BACKUP_FIX" --no-dockerfile-2 --fast --no-backup
assert_not_matches "$LAST_LOG" '^\[dockerfile-generator\] backup: ' \
    "--no-backup suppresses the backup notice"
BACKUP_FILES_AFTER="$(find "$XDG_STATE_HOME/dockerfile-generator/backups" -type f 2>/dev/null | wc -l)"
if [ "$BACKUP_FILES_BEFORE" -eq "$BACKUP_FILES_AFTER" ]; then
    pass "--no-backup writes no backup files"
else
    fail "--no-backup writes no backup files" "backup count changed from $BACKUP_FILES_BEFORE to $BACKUP_FILES_AFTER"
fi

# --check exit codes: 2 means no baseline, 1 means real drift.
CHECK_FIX="$TMP/fixtures/check"
make_python "$CHECK_FIX"
run_expect_rc 2 "check without baseline exits 2" bash "$ROOT/scripts/generate.sh" \
    --project "$CHECK_FIX" --check
assert_contains "$LAST_LOG" "no Dockerfile-1 baseline" "check without baseline explains exit 2"
assert_not_exists "$CHECK_FIX/Dockerfile-1" "check without baseline writes no Dockerfile-1"
run_ok "check baseline generation" bash "$ROOT/scripts/generate.sh" \
    --project "$CHECK_FIX" --no-dockerfile-2 --fast
awk '{ if ($1 == "EXPOSE") print "EXPOSE 9999"; else print }' \
    "$CHECK_FIX/Dockerfile-1" >"$CHECK_FIX/Dockerfile-1.tmp"
mv "$CHECK_FIX/Dockerfile-1.tmp" "$CHECK_FIX/Dockerfile-1"
run_expect_rc 1 "check detects instruction drift" bash "$ROOT/scripts/generate.sh" \
    --project "$CHECK_FIX" --check
assert_contains "$LAST_LOG" "DRIFT" "check drift names the changed group"
assert_contains "$LAST_LOG" "CHECK FAILED" "check drift fails the run"

# ---------------------------------------------------------------------------
# Installer behavior
# ---------------------------------------------------------------------------

INSTALL_ROOT="$TMP/install-project"
mkdir -p "$INSTALL_ROOT"
run_ok "installer all/platform dry-run" bash "$ROOT/scripts/install.sh" \
    --platform all --scope project --project-root "$INSTALL_ROOT" --dry-run
assert_contains "$LAST_LOG" ".opencode/skills" "installer includes OpenCode path"
assert_contains "$LAST_LOG" ".claude/skills" "installer includes Claude Code path"
assert_contains "$LAST_LOG" ".agents/skills" "installer includes agents path"
assert_contains "$LAST_LOG" ".github/skills" "installer includes Copilot path"
assert_contains "$LAST_LOG" ".devin/skills" "installer includes Devin path"
assert_contains "$LAST_LOG" ".cline/skills" "installer includes Cline path"
assert_contains "$LAST_LOG" ".kiro/skills" "installer includes Kiro path"

GLOBAL_HOME="$TMP/global-home"
mkdir -p "$GLOBAL_HOME"
run_ok "installer global dry-run" env HOME="$GLOBAL_HOME" bash "$ROOT/scripts/install.sh" \
    --platform all --scope global --dry-run
assert_contains "$LAST_LOG" ".config/opencode/skills" "global installer includes OpenCode path"
assert_contains "$LAST_LOG" ".claude/skills" "global installer includes Claude Code path"
assert_contains "$LAST_LOG" ".agents/skills" "global installer includes agents path"
assert_contains "$LAST_LOG" ".gemini/config/skills" "global installer includes Antigravity path"
assert_contains "$LAST_LOG" ".codeium/windsurf/skills" "global installer includes Devin path"
assert_contains "$LAST_LOG" ".cline/skills" "global installer includes Cline path"
assert_contains "$LAST_LOG" ".kiro/skills" "global installer includes Kiro path"
assert_not_contains "$LAST_LOG" ".github/skills" "global installer skips Copilot"

ALL_PROJECT="$TMP/install-all-project"
mkdir -p "$ALL_PROJECT"
run_ok "installer all/platform project" bash "$ROOT/scripts/install.sh" \
    --platform all --scope project --project-root "$ALL_PROJECT"
for rel in .opencode .claude .agents .cursor .github .devin .cline .kiro; do
    assert_file "$ALL_PROJECT/$rel/skills/dockerfile-generator/SKILL.md" \
        "all/project installed $rel"
done
if [ "$(find "$ALL_PROJECT" -type d -name dockerfile-generator | wc -l)" -eq 8 ]; then
    pass "all/project installs exactly eight unique destinations"
else
    fail "all/project installs exactly eight unique destinations"
fi

CLAUDE_DEST="$TMP/install/claude/dockerfile-generator"
run_ok "installer copies for Claude Code" bash "$ROOT/scripts/install.sh" \
    --platform claude --target "$CLAUDE_DEST"
assert_file "$CLAUDE_DEST/SKILL.md" "installed SKILL.md exists"
assert_exec "$CLAUDE_DEST/scripts/generate.sh" "installed generate.sh is executable"
assert_file "$CLAUDE_DEST/vendor/create-dockerfile.sh" "installed vendor runtime exists"
assert_not_exists "$CLAUDE_DEST/.git" "installed copy excludes .git"

INSTALLED_FIX="$TMP/fixtures/installed"
make_python "$INSTALLED_FIX"
run_ok "installed skill generates" bash "$CLAUDE_DEST/scripts/generate.sh" \
    --project "$INSTALLED_FIX" --no-dockerfile-2 --fast
assert_file "$INSTALLED_FIX/Dockerfile-1" "installed skill wrote Dockerfile-1"

run_fail "installer refuses overwrite" bash "$ROOT/scripts/install.sh" \
    --platform claude --target "$CLAUDE_DEST"

run_ok "installer force dry-run" bash "$ROOT/scripts/install.sh" \
    --platform claude --target "$CLAUDE_DEST" --force --dry-run

# Destructive destinations must be rejected before anything is removed.
SELF_SKILL="$TMP/self-skill"
cp -a "$ROOT" "$SELF_SKILL"
run_fail "installer rejects its own source directory" bash "$SELF_SKILL/scripts/install.sh" \
    --platform claude --target "$SELF_SKILL" --force
assert_contains "$LAST_LOG" "refusing to install over the skill source" "self-target error is clear"
assert_file "$SELF_SKILL/SKILL.md" "self-target attempt leaves the source intact"

run_fail "installer rejects a destination inside its source" bash "$SELF_SKILL/scripts/install.sh" \
    --platform claude --target "$SELF_SKILL/installed" --force
assert_contains "$LAST_LOG" "destination inside the skill source" "inside-source error is clear"
assert_not_exists "$SELF_SKILL/installed" "inside-source attempt writes nothing"

run_fail "installer rejects a destination containing its source" bash "$SELF_SKILL/scripts/install.sh" \
    --platform claude --target "$TMP" --force
assert_contains "$LAST_LOG" "contains the skill source" "contains-source error is clear"
assert_file "$SELF_SKILL/SKILL.md" "contains-source attempt leaves the source intact"

run_fail "installer rejects the filesystem root" bash "$ROOT/scripts/install.sh" \
    --platform claude --target / --force --dry-run
assert_contains "$LAST_LOG" "refusing unsafe destination" "root destination is rejected"

FAKE_HOME="$TMP/fake-home"
mkdir -p "$FAKE_HOME"
run_fail "installer rejects the home directory itself" env HOME="$FAKE_HOME" \
    bash "$ROOT/scripts/install.sh" --platform claude --target "$FAKE_HOME" --force --dry-run
assert_contains "$LAST_LOG" "refusing unsafe destination" "home destination is rejected"

run_fail "installer rejects / as a project root" bash "$ROOT/scripts/install.sh" \
    --platform claude --scope project --project-root / --dry-run
assert_contains "$LAST_LOG" "refusing unsafe project root" "root project root is rejected"

run_fail "installer rejects home as a project root" env HOME="$FAKE_HOME" \
    bash "$ROOT/scripts/install.sh" --platform claude --scope project \
    --project-root "$FAKE_HOME" --dry-run
assert_contains "$LAST_LOG" "refusing unsafe project root" "home project root is rejected"
assert_not_exists "$FAKE_HOME/.claude" "unsafe project root writes nothing"

# --platform all preflights every destination before writing any of them.
PREFLIGHT_ROOT="$TMP/install-preflight"
mkdir -p "$PREFLIGHT_ROOT/.kiro/skills/dockerfile-generator"
printf 'keep\n' >"$PREFLIGHT_ROOT/.kiro/skills/dockerfile-generator/marker"
run_fail "installer all preflights conflicts" bash "$ROOT/scripts/install.sh" \
    --platform all --scope project --project-root "$PREFLIGHT_ROOT"
assert_contains "$LAST_LOG" "destination(s) already exist" "all preflight lists conflicts"
assert_not_exists "$PREFLIGHT_ROOT/.claude/skills/dockerfile-generator" "all preflight writes nothing before failing"
assert_file "$PREFLIGHT_ROOT/.kiro/skills/dockerfile-generator/marker" "all preflight preserves the existing destination"

# Forced replacement is atomic and removes stale files.
printf 'stale\n' >"$CLAUDE_DEST/stale.txt"
run_ok "installer force replaces an existing copy" bash "$ROOT/scripts/install.sh" \
    --platform claude --target "$CLAUDE_DEST" --force
assert_file "$CLAUDE_DEST/SKILL.md" "force replacement installs SKILL.md"
assert_not_exists "$CLAUDE_DEST/stale.txt" "force replacement removes stale files"
if find "$(dirname "$CLAUDE_DEST")" -maxdepth 1 -name '.dockerfile-generator.*' -print -quit | grep -q .; then
    fail "installer leaves no temporary directories"
else
    pass "installer leaves no temporary directories"
fi

UNINSTALL_DEST="$TMP/install/uninstall/dockerfile-generator"
run_ok "installer final copy for uninstall" bash "$ROOT/scripts/install.sh" \
    --platform claude --target "$UNINSTALL_DEST"
run_ok "installer uninstalls a copy" bash "$ROOT/scripts/install.sh" \
    --platform claude --target "$UNINSTALL_DEST" --uninstall
assert_not_exists "$UNINSTALL_DEST" "uninstall removes the destination"

NOT_A_SKILL="$TMP/not-a-skill"
mkdir -p "$NOT_A_SKILL"
printf 'keep\n' >"$NOT_A_SKILL/user.txt"
run_fail "uninstall refuses an unrelated directory" bash "$ROOT/scripts/install.sh" \
    --platform claude --target "$NOT_A_SKILL" --uninstall
assert_contains "$LAST_LOG" "not a dockerfile-generator skill" "uninstall refusal is clear"
assert_file "$NOT_A_SKILL/user.txt" "uninstall refusal leaves the directory intact"

SPACE_INSTALL="$TMP/install/space dir/dockerfile-generator"
run_ok "installer path with spaces" bash "$ROOT/scripts/install.sh" \
    --platform kiro --target "$SPACE_INSTALL"
assert_file "$SPACE_INSTALL/SKILL.md" "installer handles spaces in the target path"

LINK_DEST="$TMP/install/link/dockerfile-generator"
run_ok "installer symlink" bash "$ROOT/scripts/install.sh" \
    --platform kiro --target "$LINK_DEST" --link
assert_symlink "$LINK_DEST" "installed Kiro skill is a symlink"
assert_file "$LINK_DEST/SKILL.md" "symlinked SKILL.md is readable"

LINK_FIX="$TMP/fixtures/link"
make_python "$LINK_FIX"
run_ok "symlinked skill generates" bash "$LINK_DEST/scripts/generate.sh" \
    --project "$LINK_FIX" --no-dockerfile-2 --fast
assert_file "$LINK_FIX/Dockerfile-1" "symlinked skill wrote Dockerfile-1"

# Removing/replacing a symlink must operate on the link, never its target.
run_ok "installer uninstalls a symlink" bash "$ROOT/scripts/install.sh" \
    --platform kiro --target "$LINK_DEST" --uninstall
assert_not_exists "$LINK_DEST" "uninstall removes the symlink"
assert_not_symlink "$LINK_DEST" "uninstall does not leave a broken symlink"
assert_file "$ROOT/SKILL.md" "uninstalling a symlink leaves the source intact"

SYMLINK_TARGET="$TMP/install/symlink-target"
mkdir -p "$SYMLINK_TARGET"
printf 'keep\n' >"$SYMLINK_TARGET/marker"
LINK_REPLACE="$TMP/install/symlink-replace"
ln -s "$SYMLINK_TARGET" "$LINK_REPLACE"
run_ok "installer force replaces a symlink" bash "$ROOT/scripts/install.sh" \
    --platform kiro --target "$LINK_REPLACE" --force
assert_file "$SYMLINK_TARGET/marker" "force replacement leaves the symlink target intact"
assert_not_symlink "$LINK_REPLACE" "force replacement installs a real directory"
assert_file "$LINK_REPLACE/SKILL.md" "force replacement installs SKILL.md"

run_fail "copilot global scope rejected" bash "$ROOT/scripts/install.sh" \
    --platform copilot --scope global --dry-run
assert_contains "$LAST_LOG" "no official global skills path" "Copilot global error is clear"

run_fail "installer rejects target with all" bash "$ROOT/scripts/install.sh" \
    --platform all --target "$TMP/nope"

# ---------------------------------------------------------------------------
# Hygiene
# ---------------------------------------------------------------------------

if find "$ROOT/vendor" -type d -name '__pycache__' -print -quit | grep -q .; then
    fail "vendored runtime has no __pycache__"
else
    pass "vendored runtime has no __pycache__"
fi
if find "$ROOT/vendor" -type f \( -name '*.pyc' -o -name '*.pyo' \) -print -quit | grep -q .; then
    fail "vendored runtime has no bytecode files"
else
    pass "vendored runtime has no bytecode files"
fi

printf '\n%d passed, %d failed\n' "$PASS" "$FAIL"
if [ "$FAIL" -ne 0 ]; then
    exit 1
fi
printf 'SMOKE OK\n'
