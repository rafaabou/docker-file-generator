"""Coverage tests for the Go and Rust detect/render modules.

Direct unit tests over detect_go/detect_rust + render_*: exercise the branches
the legacy-migration suite skips (toolchain overrides, ldflags -X mapping,
workspaces, vendoring, CGO, release profiles) and assert on the generated
Dockerfile-1 content, not on implementation trivia.
"""

from __future__ import annotations

from pathlib import Path

from docker_file_generator.render.go_lang import detect_go, detects, render_go
from docker_file_generator.render.postprocess import RenderOptions
from docker_file_generator.render.rust_lang import _kv_value, detect_rust, detects_rust, render_rust, rust_image

GO_MOD = "module example.com/myapp\n\ngo 1.22\n"


def write(root: Path, name: str, text: str) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


# --------------------------------------------------------------------------
# Go: detection
# --------------------------------------------------------------------------


def test_detects_go_module(tmp_path: Path) -> None:
    assert detects(tmp_path) is False
    write(tmp_path, "go.mod", GO_MOD)
    assert detects(tmp_path) is True


def test_detect_go_version_prefers_toolchain(tmp_path: Path) -> None:
    write(tmp_path, "go.mod", 'module example.com/myapp\n\ngo 1.21.5\n\ntoolchain go1.22.3\n')
    facts = detect_go(tmp_path)
    assert facts.version == "1.22.3"
    assert facts.minor == "1.22"
    assert "[PASS] Go version: 1.22.3" in facts.detective_lines()

    write(tmp_path, "go.mod", GO_MOD)
    facts = detect_go(tmp_path)
    assert facts.version == "1.22"
    assert facts.minor == "1.22"


def test_detect_go_port_from_run_literal(tmp_path: Path) -> None:
    write(tmp_path, "go.mod", GO_MOD)
    write(tmp_path, "main.go", 'package main\n\nfunc main() {\n\tr := newRouter()\n\tr.Run(":8080")\n}\n')
    facts = detect_go(tmp_path)
    assert facts.port == "8080"
    assert facts.port_source == "port literal in .Run() call"
    assert "port" not in facts.guessed


def test_detect_go_port_default_when_no_run_port(tmp_path: Path) -> None:
    write(tmp_path, "go.mod", GO_MOD)
    write(tmp_path, "main.go", "package main\n\nfunc main() {\n\tr := newRouter()\n\tr.Run()\n}\n")
    facts = detect_go(tmp_path)
    assert facts.port == "8080"
    assert facts.port_source == "framework default (no .Run() port in source)"
    assert facts.guessed == ["port", "health"]


def test_detect_go_health_route(tmp_path: Path) -> None:
    write(
        tmp_path,
        "main.go",
        'package main\n\nimport "net/http"\n\nfunc main() {\n\tmux := http.NewServeMux()\n\tmux.HandleFunc("/health", handler)\n\thttp.ListenAndServe(":8080", mux)\n}\n',
    )
    facts = detect_go(tmp_path)
    assert facts.health_path == "/health"
    assert facts.health_guessed is False
    assert facts.guessed == ["port"]


def test_detect_go_https_and_cgo(tmp_path: Path) -> None:
    write(tmp_path, "go.mod", GO_MOD)
    write(tmp_path, "main.go", 'package main\n\nimport _ "crypto/tls"\n\n// #cgo LDFLAGS: -X main.version=${APP_VERSION}\n\nfunc main() { }\n')
    facts = detect_go(tmp_path)
    assert facts.https is True
    assert facts.cgo is True
    assert facts.builder_apks == "RUN apk add --no-cache git gcc musl-dev"
    assert facts.build_cmd.startswith("RUN go build ")


def test_detect_go_ldflags_version_revision_and_plain(tmp_path: Path) -> None:
    write(tmp_path, "go.mod", GO_MOD)
    write(tmp_path, "Makefile", 'app:\n\tgo build -ldflags="-s -w -X main.version=${APP_VERSION} -X main.Commit=${REVISION} -X main.buildid=${BUILDID}" -o myapp .\n')
    facts = detect_go(tmp_path)
    assert facts.ldflags == '-ldflags="-s -w -X main.version=${APP_VERSION} -X main.Commit=${REVISION} -X main.buildid="'
    assert facts.version_args == "ARG APP_VERSION=latest\nARG REVISION=latest"


def test_detect_go_ldflags_without_symbols(tmp_path: Path) -> None:
    write(tmp_path, "go.mod", GO_MOD)
    write(tmp_path, "Makefile", 'app:\n\tgo build -ldflags="-s -w" -o myapp .\n')
    facts = detect_go(tmp_path)
    assert facts.ldflags == '-ldflags="-s -w -X main.version=${APP_VERSION}"'
    assert facts.version_args == "ARG APP_VERSION=latest"


def test_detect_go_build_line(tmp_path: Path) -> None:
    write(tmp_path, "go.mod", GO_MOD)
    write(tmp_path, "Makefile", "app:\n\tgo build -o mybin ./cmd/mybin\n")
    write(tmp_path, "cmd/mybin/main.go", "package main\n\nfunc main() { }\n")
    facts = detect_go(tmp_path)
    assert facts.binary == "mybin"
    assert facts.binary_source == "project build line"
    assert facts.main_package == "./cmd/mybin"


def test_detect_go_build_line_variable_target(tmp_path: Path) -> None:
    write(tmp_path, "go.mod", GO_MOD)
    write(tmp_path, "Makefile", "app:\n\tgo build -o ${BIN} ./cmd/mybin\n")
    facts = detect_go(tmp_path)
    assert facts.binary == tmp_path.name
    assert facts.binary_source == "directory name (-o target is a variable)"


def test_detect_go_no_build_line(tmp_path: Path) -> None:
    write(tmp_path, "go.mod", GO_MOD)
    facts = detect_go(tmp_path)
    assert facts.binary == tmp_path.name
    assert facts.binary_source == "directory name (no build line found)"


def test_detect_go_single_cmd_main(tmp_path: Path) -> None:
    write(tmp_path, "go.mod", GO_MOD)
    write(tmp_path, "cmd/server/main.go", "package main\n\nfunc main() { }\n")
    facts = detect_go(tmp_path)
    assert facts.main_package == "./cmd/server"


def test_detect_go_ambiguous_cmd_mains(tmp_path: Path) -> None:
    write(tmp_path, "go.mod", GO_MOD)
    write(tmp_path, "cmd/alpha/main.go", "package main\n\nfunc main() { }\n")
    write(tmp_path, "cmd/beta/main.go", "package main\n\nfunc main() { }\n")
    facts = detect_go(tmp_path)
    assert facts.main_package == "."
    assert facts.warnings == ["Ambiguous cmd/ layout (multiple mains) - defaulted to '.', fix GO_MAIN_PKG manually if the build fails"]
    assert "[WARN] Ambiguous cmd/ layout" in "\n".join(facts.detective_lines())


def test_detect_go_vendored(tmp_path: Path) -> None:
    write(tmp_path, "go.mod", GO_MOD)
    write(tmp_path, "go.sum", "")
    write(tmp_path, "vendor/modules.txt", "# vendor/modules.txt\n")
    facts = detect_go(tmp_path)
    assert facts.vendored is True
    assert facts.vendor_copy == "COPY vendor/ ./vendor/"
    assert facts.mod_flag == "-mod=vendor"
    assert facts.download_run == ""
    assert "-mod=vendor" in facts.build_cmd


def test_detect_go_workspace_copies_workspace_files(tmp_path: Path) -> None:
    write(tmp_path, "go.mod", GO_MOD)
    write(tmp_path, "go.work", "go 1.22\n\nuse ./myapp\n")
    facts = detect_go(tmp_path)
    assert facts.notes == ["[PASS] Type: workspace"]
    assert facts.deps_copy == "COPY go.mod ./\nCOPY go.work ./"
    write(tmp_path, "go.work.sum", "")
    facts = detect_go(tmp_path)
    assert facts.deps_copy == "COPY go.mod ./\nCOPY go.work ./\nCOPY go.work.sum ./"


def test_detect_go_go_sum_uses_copy_pair(tmp_path: Path) -> None:
    write(tmp_path, "go.mod", GO_MOD)
    write(tmp_path, "go.sum", "")
    facts = detect_go(tmp_path)
    assert facts.deps_copy == "COPY go.mod go.sum ./"


# --------------------------------------------------------------------------
# Go: rendering
# --------------------------------------------------------------------------


def test_render_go_build(tmp_path: Path) -> None:
    write(tmp_path, "go.mod", GO_MOD)
    write(tmp_path, "Makefile", 'app:\n\tgo build -ldflags="-s -w -X main.version=${APP_VERSION}" -o myapp .\n')
    facts = detect_go(tmp_path)
    result = render_go(facts, tmp_path, RenderOptions())
    dockerfile = result.dockerfile_1
    assert "FROM golang:1.22-alpine AS builder" in dockerfile
    assert "RUN apk add --no-cache git" in dockerfile
    assert "WORKDIR /app" in dockerfile
    assert "# Version stamp for -X symbols (ldflags line below); override with --build-arg" in dockerfile
    assert "ARG APP_VERSION=latest" in dockerfile
    assert "COPY go.mod ./" in dockerfile
    assert "COPY . ." in dockerfile
    assert 'RUN CGO_ENABLED=0 go build -ldflags="-s -w -X main.version=${APP_VERSION}" -o myapp .' in dockerfile
    assert f"FROM {facts.alpine_image}" in dockerfile
    assert "COPY --from=builder /app/myapp /usr/local/bin/myapp" in dockerfile
    assert "EXPOSE 8080" in dockerfile
    assert "USER app" in dockerfile
    assert 'ENTRYPOINT ["/sbin/tini", "--"]' in dockerfile
    assert 'CMD ["myapp"]' in dockerfile


def test_render_go_cgo_builder(tmp_path: Path) -> None:
    write(tmp_path, "go.mod", GO_MOD)
    write(tmp_path, "cmd/app/main.go", 'package main\n\n// #cgo LDFLAGS: -X main.version=${APP_VERSION}\n\nfunc main() { }\n')
    facts = detect_go(tmp_path)
    assert facts.cgo is True
    result = render_go(facts, tmp_path, RenderOptions())
    dockerfile = result.dockerfile_1
    assert "RUN apk add --no-cache git gcc musl-dev" in dockerfile
    assert "RUN go build -ldflags=" in dockerfile
    assert "CGO_ENABLED=0" not in dockerfile


def test_render_go_vendored_build(tmp_path: Path) -> None:
    write(tmp_path, "go.mod", GO_MOD)
    write(tmp_path, "vendor/modules.txt", "# vendor/modules.txt\n")
    facts = detect_go(tmp_path)
    result = render_go(facts, tmp_path, RenderOptions())
    dockerfile = result.dockerfile_1
    assert "COPY vendor/ ./vendor/" in dockerfile
    assert "-mod=vendor" in dockerfile
    assert "RUN go mod download" not in dockerfile


def test_render_go_healthcheck(tmp_path: Path) -> None:
    write(tmp_path, "go.mod", GO_MOD)
    write(
        tmp_path,
        "main.go",
        'package main\n\nimport "net/http"\n\nfunc main() {\n\tmux := http.NewServeMux()\n\tmux.HandleFunc("/health", handler)\n\thttp.ListenAndServe(":8080", mux)\n}\n',
    )
    facts = detect_go(tmp_path)
    assert facts.health_guessed is False
    result = render_go(facts, tmp_path, RenderOptions())
    dockerfile = result.dockerfile_1
    assert "EXPOSE 8080" in dockerfile
    assert "HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3" in dockerfile
    assert "CMD wget -qO- http://localhost:8080/health" in dockerfile


def test_render_go_client_shape_when_guessing(tmp_path: Path) -> None:
    write(tmp_path, "go.mod", GO_MOD)
    write(tmp_path, "Makefile", "app:\n\tgo build -o myapp .\n")
    facts = detect_go(tmp_path)
    assert facts.guessed == ["port", "health"]
    result = render_go(facts, tmp_path, RenderOptions())
    dockerfile = result.dockerfile_1
    assert "# no HEALTHCHECK: client shape" in dockerfile
    assert "VOLUME" not in dockerfile


def test_detect_go_skips_test_files_and_generator_itself(tmp_path: Path) -> None:
    write(tmp_path, "go.mod", GO_MOD)
    write(tmp_path, "main_test.go", 'package main\n\nfunc TestRun() { r.Run(":9999") } // _test.go\n')
    write(tmp_path, "create-dockerfile.sh", "#!/bin/sh\ngo build -o evil .\n")
    facts = detect_go(tmp_path)
    assert facts.port == "8080"
    assert facts.binary == tmp_path.name


# --------------------------------------------------------------------------
# Rust: detection
# --------------------------------------------------------------------------


def test_detects_rust_project(tmp_path: Path) -> None:
    assert detects_rust(tmp_path) is False
    write(tmp_path, "Cargo.toml", '[package]\nname = "hello"\nversion = "0.1.0"\n')
    assert detects_rust(tmp_path) is True


def test_rust_image_from_toolchain_file(tmp_path: Path) -> None:
    write(tmp_path, "rust-toolchain.toml", '[toolchain]\nchannel = "1.85.0"\n')
    assert rust_image(tmp_path) == ("rust:1.85-alpine", "registry default")
    write(tmp_path, "rust-toolchain.toml", '[toolchain]\nchannel = "nightly"\n')
    assert rust_image(tmp_path) == ("rust:1.89-alpine", "registry default")


def test_detect_rust_single_crate(tmp_path: Path) -> None:
    write(tmp_path, "Cargo.toml", '[package]\nname = "hello"\nversion = "0.1.0"\n')
    facts = detect_rust(tmp_path)
    assert facts.image == "rust:1.89-alpine"
    assert facts.image_source == "registry default"
    assert facts.image_console == "1.89-alpine"
    assert facts.package == "hello"
    assert facts.binary == "hello"
    assert facts.workspace is False


def test_detect_rust_single_crate_fallbacks(tmp_path: Path) -> None:
    write(tmp_path, "Cargo.toml", '[package]\nversion = "0.1.0"\n')
    facts = detect_rust(tmp_path)
    assert facts.package == tmp_path.name
    assert facts.binary == tmp_path.name


def test_detect_rust_workspace_member_crates(tmp_path: Path) -> None:
    write(tmp_path, "Cargo.toml", '[workspace]\nmembers = ["api"]\n\n[[bin]]\nname = "api"\n')
    write(tmp_path, "api/Cargo.toml", '[package]\nname = "api"\nversion = "0.1.0"\n')
    facts = detect_rust(tmp_path)
    assert facts.workspace is True
    assert facts.main_crate == "api"
    assert facts.package == "api"
    assert facts.binary == "api"


def test_detect_rust_workspace_fallbacks(tmp_path: Path) -> None:
    write(tmp_path, "Cargo.toml", "[workspace]\n")
    facts = detect_rust(tmp_path)
    assert facts.workspace is True
    assert facts.main_crate == tmp_path.name
    assert facts.package == tmp_path.name
    assert facts.binary == tmp_path.name


def test_detect_rust_workspace_build_command(tmp_path: Path) -> None:
    write(tmp_path, "Cargo.toml", '[workspace]\nmembers = ["api"]\n\n[[bin]]\nname = "api"\n')
    write(tmp_path, "api/Cargo.toml", '[package]\nname = "api"\nversion = "0.1.0"\n')
    write(tmp_path, "Cargo.lock", "")
    facts = detect_rust(tmp_path)
    assert facts.workspace is True
    assert facts.build == "RUN cargo build --release --locked --package api"
    assert facts.expose == "EXPOSE 9000 9001"


def test_detect_rust_cargo_config(tmp_path: Path) -> None:
    write(tmp_path, "Cargo.toml", '[package]\nname = "hello"\nversion = "0.1.0"\n')
    write(tmp_path, ".cargo/config.toml", "[build]\n")
    facts = detect_rust(tmp_path)
    assert facts.cargo_copy == "COPY .cargo/config.toml ./.cargo/config.toml"
    assert "[PASS] Cargo config: .cargo/config.toml copied early" in facts.notes


def test_detect_rust_legacy_cargo_config(tmp_path: Path) -> None:
    write(tmp_path, "Cargo.toml", '[package]\nname = "hello"\nversion = "0.1.0"\n')
    write(tmp_path, ".cargo/config", "[build]\n")
    facts = detect_rust(tmp_path)
    assert facts.cargo_copy == "COPY .cargo/config ./.cargo/config"


def test_detect_rust_framework_and_port(tmp_path: Path) -> None:
    write(tmp_path, "Cargo.toml", '[package]\nname = "hello"\nversion = "0.1.0"\n\n[dependencies]\naxum = "0.7.0"\n')
    write(tmp_path, "src/main.rs", 'fn main() {\n    let port = std::env::var("PORT").unwrap_or("8080".to_string());\n}\n')
    facts = detect_rust(tmp_path)
    assert facts.framework == "axum"
    assert facts.port == "8080"
    assert facts.guessed == ["health"]


def test_detect_rust_single_crate_cargo_lock(tmp_path: Path) -> None:
    write(tmp_path, "Cargo.toml", '[package]\nname = "hello"\nversion = "0.1.0"\n')
    write(tmp_path, "Cargo.lock", "")
    facts = detect_rust(tmp_path)
    assert facts.build == "RUN find . -path ./target -prune -o -name '*.rs' -exec touch -c {} + 2>/dev/null; cargo build --release --locked"
    assert "Cargo.lock" in facts.copy_block
    assert facts.expose == f"EXPOSE {facts.port}"
# --------------------------------------------------------------------------
# Rust: rendering
# --------------------------------------------------------------------------


def test_render_rust_single_crate(tmp_path: Path) -> None:
    write(tmp_path, "Cargo.toml", '[package]\nname = "hello"\nversion = "0.1.0"\n')
    facts = detect_rust(tmp_path)
    result = render_rust(facts, tmp_path, RenderOptions())
    dockerfile = result.dockerfile_1
    assert "FROM rust:1.89-alpine AS builder" in dockerfile
    assert "RUN apk add --no-cache musl-dev pkgconfig openssl-dev openssl-libs-static" in dockerfile
    assert "WORKDIR /app" in dockerfile
    assert "COPY Cargo.toml ./" in dockerfile
    assert "cargo build --release" in dockerfile
    assert f"FROM {facts.alpine_image}" in dockerfile
    assert f"COPY --from=builder /app/target/release/{facts.binary} /usr/local/bin/{facts.binary}" in dockerfile
    assert "EXPOSE 9000" in dockerfile
    assert 'CMD ["hello"]' in dockerfile


def test_render_rust_single_crate_locked(tmp_path: Path) -> None:
    write(tmp_path, "Cargo.toml", '[package]\nname = "hello"\nversion = "0.1.0"\n')
    write(tmp_path, "Cargo.lock", "")
    facts = detect_rust(tmp_path)
    assert facts.build == "RUN find . -path ./target -prune -o -name '*.rs' -exec touch -c {} + 2>/dev/null; cargo build --release --locked"
    result = render_rust(facts, tmp_path, RenderOptions())
    dockerfile = result.dockerfile_1
    assert "COPY Cargo.toml Cargo.lock ./" in dockerfile
    assert "cargo build --release --locked" in dockerfile


def test_render_rust_workspace(tmp_path: Path) -> None:
    write(tmp_path, "Cargo.toml", '[workspace]\nmembers = ["api"]\n\n[[bin]]\nname = "api"\n')
    write(tmp_path, "api/Cargo.toml", '[package]\nname = "api"\nversion = "0.1.0"\n')
    facts = detect_rust(tmp_path)
    result = render_rust(facts, tmp_path, RenderOptions())
    dockerfile = result.dockerfile_1
    assert "COPY . ." in dockerfile
    assert "RUN cargo build --release --package api" in dockerfile
    assert "EXPOSE 9000 9001" in dockerfile


def test_render_rust_toolchain_image(tmp_path: Path) -> None:
    write(tmp_path, "Cargo.toml", '[package]\nname = "hello"\nversion = "0.1.0"\n')
    write(tmp_path, "rust-toolchain.toml", '[toolchain]\nchannel = "1.85.0"\n')
    facts = detect_rust(tmp_path)
    assert facts.image == "rust:1.85-alpine"
    result = render_rust(facts, tmp_path, RenderOptions())
    dockerfile = result.dockerfile_1
    assert "FROM rust:1.85-alpine AS builder" in dockerfile


def test_rust_detective_lines_report_workspace(tmp_path: Path) -> None:
    write(tmp_path, "Cargo.toml", '[workspace]\nmembers = ["api"]\n\n[[bin]]\nname = "api"\n')
    facts = detect_rust(tmp_path)
    lines = facts.detective_lines()
    assert "[PASS] Type: workspace" in lines
    assert "[PASS] Main crate: api" in lines


def test_rust_kv_value_missing_file_returns_empty(tmp_path: Path) -> None:
    assert _kv_value("name", tmp_path / "does-not-exist" / "Cargo.toml") == ""


def test_detect_rust_workspace_members_fallback(tmp_path: Path) -> None:
    write(tmp_path, "Cargo.toml", '[workspace]\nmembers = ["crates/api"]\n')
    facts = detect_rust(tmp_path)
    assert facts.workspace is True
    assert facts.main_crate == "crates/api"


def test_detect_rust_workspace_members_empty_list(tmp_path: Path) -> None:
    write(tmp_path, "Cargo.toml", "[workspace]\nmembers = [\n]\n")
    facts = detect_rust(tmp_path)
    assert facts.workspace is True
    assert facts.main_crate == tmp_path.name


def test_detect_rust_skips_excluded_dirs_and_target_lines(tmp_path: Path) -> None:
    write(tmp_path, "Cargo.toml", '[package]\nname = "hello"\nversion = "0.1.0"\n')
    write(tmp_path, "src/main.rs", "fn main() {\n    // target/ holds build artifacts, not sources\n}\n")
    write(tmp_path, "node_modules/pkg/lib.rs", "fn helper() { listen 0.0.0.0:9000; }\n")
    facts = detect_rust(tmp_path)
    assert facts.port == "9000"
    assert facts.guessed == ["port", "health"]
