#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
MODE="${1:---check}"
GENERATOR="$ROOT/create-dockerfile.sh"
LEGACY="$ROOT/legacy/create-dockerfile-legacy.sh"
RUN_ALL="$ROOT/all/dockerfile-tests/run-all.sh"
CERTIFY="$ROOT/all/dockerfile-tests/certify-all.sh"

GENERATOR_COPIES=(
    "$ROOT/dockerfile-generator/create-dockerfile.sh"
    "$ROOT/src/ai-service/create-dockerfile.sh"
    "$ROOT/src/chartmuseum/create-dockerfile.sh"
    "$ROOT/src/store-admin/create-dockerfile.sh"
    "$ROOT/src/store-front/create-dockerfile.sh"
    "$ROOT/src/virtual-customer/create-dockerfile.sh"
    "$ROOT/src/virtual-worker/create-dockerfile.sh"
)
# The wrapper is useless without the renderer it delegates to, so every mirror
# needs legacy/create-dockerfile-legacy.sh next to it.
LEGACY_COPIES=(
    "$ROOT/dockerfile-generator/legacy/create-dockerfile-legacy.sh"
    "$ROOT/src/ai-service/legacy/create-dockerfile-legacy.sh"
    "$ROOT/src/chartmuseum/legacy/create-dockerfile-legacy.sh"
    "$ROOT/src/store-admin/legacy/create-dockerfile-legacy.sh"
    "$ROOT/src/store-front/legacy/create-dockerfile-legacy.sh"
    "$ROOT/src/virtual-customer/legacy/create-dockerfile-legacy.sh"
    "$ROOT/src/virtual-worker/legacy/create-dockerfile-legacy.sh"
)
RUN_ALL_COPIES=(
    "$ROOT/dockerfile-generator/run-all.sh"
    "$ROOT/dockerfile-generator/all/dockerfile-tests/run-all.sh"
)
CERTIFY_COPIES=(
    "$ROOT/dockerfile-generator/all/dockerfile-tests/certify-all.sh"
)

check_group() {
    local master="$1"
    shift
    local copy failed=0
    for copy in "$@"; do
        if [ ! -f "$copy" ]; then
            printf 'MISSING %s\n' "$copy" >&2
            failed=1
        elif ! cmp -s "$master" "$copy"; then
            printf 'DRIFT %s != %s\n' "$copy" "$master" >&2
            failed=1
        fi
    done
    return "$failed"
}

# Every mirror carries a full working copy: wrapper + renderer + Python CLI +
# config + docs. A mirror that cannot generate on its own is not a mirror.
MIRRORS=(
    "$ROOT/dockerfile-generator"
    "$ROOT/src/ai-service"
    "$ROOT/src/chartmuseum"
    "$ROOT/src/store-admin"
    "$ROOT/src/store-front"
    "$ROOT/src/virtual-customer"
    "$ROOT/src/virtual-worker"
)

# Files mirrored into every service mirror: the CLI must work there, so the
# wrapper, the Python package, the global config and the docs travel together.
MIRROR_FILES=(
    "pyproject.toml"
    "LICENSE"
    "README.md"
    "USER-GUIDE.md"
    "CHANGES.md"
    "config/defaults.yaml"
    "docs/CONFIGURATION.md"
    "docs/RESOLVED-EXAMPLE.json"
    "docs/user-guide.css"
    "docs/build-guide-pdf.sh"
)
MIRROR_DIRS=(
    "docker_file_generator"
    "tests"
)

# Harness-only files: the dockerfile-generator mirror owns a full test tree, the
# service mirrors keep only the generator (mirroring a harness that cannot run
# there would be misleading).
HARNESS_MIRROR="$ROOT/dockerfile-generator"
HARNESS_FILES=(
    "USER-GUIDE.pdf"
    "all/dockerfile-tests/run-all.sh"
    "all/dockerfile-tests/certify-all.sh"
    "all/dockerfile-tests/golden-corpus.sh"
    "all/dockerfile-tests/sync-copies.sh"
    "all/dockerfile-tests/golden/manifest.tsv"
    "all/dockerfile-tests/configs/non-default.yaml"
)

# CI checks out only the public tree, so service mirrors under src/ are absent.
# SYNC_HARNESS_ONLY=1 restricts parity checks to the committed harness mirror.
if [ "${SYNC_HARNESS_ONLY:-0}" = "1" ]; then
    GENERATOR_COPIES=("$ROOT/dockerfile-generator/create-dockerfile.sh")
    LEGACY_COPIES=("$ROOT/dockerfile-generator/legacy/create-dockerfile-legacy.sh")
    MIRRORS=("$HARNESS_MIRROR")
fi

# Directories that must never be copied (build output and caches).
copy_tree() {
    local src="$1" dst="$2"
    rm -rf "$dst"
    mkdir -p "$dst"
    # tar keeps the tree copyable without rsync (not installed everywhere).
    tar -C "$src" --exclude='__pycache__' --exclude='*.pyc' -cf - . | tar -C "$dst" -xf -
}

sync_tree() {
    local mirror="$1" relative="$2"
    case "$relative" in
        docker_file_generator|tests) copy_tree "$ROOT/$relative" "$mirror/$relative" ;;
        *) mkdir -p "$mirror/$(dirname -- "$relative")"; cp "$ROOT/$relative" "$mirror/$relative" ;;
    esac
}

check_tree() {
    local mirror="$1" relative="$2" failed=0
    case "$relative" in
        docker_file_generator|tests)
            if [ ! -d "$mirror/$relative" ]; then
                printf 'MISSING %s\n' "$mirror/$relative" >&2
                failed=1
            elif ! diff -r -q -x '__pycache__' -x '*.pyc' "$ROOT/$relative" "$mirror/$relative" >/dev/null 2>&1; then
                printf 'DRIFT %s != %s\n' "$mirror/$relative" "$ROOT/$relative" >&2
                failed=1
            fi
            ;;
        *)
            if [ ! -f "$mirror/$relative" ]; then
                printf 'MISSING %s\n' "$mirror/$relative" >&2
                failed=1
            elif ! cmp -s "$ROOT/$relative" "$mirror/$relative"; then
                printf 'DRIFT %s != %s\n' "$mirror/$relative" "$ROOT/$relative" >&2
                failed=1
            fi
            ;;
    esac
    return "$failed"
}

check_mirrors() {
    local mirror relative failed=0
    for mirror in "${MIRRORS[@]}"; do
        [ -d "$mirror" ] || { printf 'MISSING MIRROR %s\n' "$mirror" >&2; failed=1; continue; }
        for relative in "${MIRROR_FILES[@]}"; do
            check_tree "$mirror" "$relative" || failed=1
        done
        for relative in "${MIRROR_DIRS[@]}"; do
            check_tree "$mirror" "$relative" || failed=1
        done
        if [ "$mirror" = "$HARNESS_MIRROR" ]; then
            for relative in "${HARNESS_FILES[@]}"; do
                check_tree "$mirror" "$relative" || failed=1
            done
        fi
    done
    return "$failed"
}

sync_mirrors() {
    local mirror relative
    for mirror in "${MIRRORS[@]}"; do
        [ -d "$mirror" ] || continue
        for relative in "${MIRROR_FILES[@]}"; do
            sync_tree "$mirror" "$relative"
        done
        for relative in "${MIRROR_DIRS[@]}"; do
            sync_tree "$mirror" "$relative"
        done
        if [ "$mirror" = "$HARNESS_MIRROR" ]; then
            for relative in "${HARNESS_FILES[@]}"; do
                sync_tree "$mirror" "$relative"
            done
        fi
    done
}

check_copies() {
    local failed=0
    check_group "$GENERATOR" "${GENERATOR_COPIES[@]}" || failed=1
    check_group "$LEGACY" "${LEGACY_COPIES[@]}" || failed=1
    check_group "$RUN_ALL" "${RUN_ALL_COPIES[@]}" || failed=1
    check_group "$CERTIFY" "${CERTIFY_COPIES[@]}" || failed=1
    check_mirrors || failed=1
    [ "$failed" = 0 ] && printf 'COPY PARITY OK\n'
    return "$failed"
}

sync_copies() {
    local copy
    for copy in "${GENERATOR_COPIES[@]}"; do
        mkdir -p "$(dirname -- "$copy")"
        cp "$GENERATOR" "$copy"
    done
    for copy in "${LEGACY_COPIES[@]}"; do
        mkdir -p "$(dirname -- "$copy")"
        cp "$LEGACY" "$copy"
    done
    for copy in "${RUN_ALL_COPIES[@]}"; do
        mkdir -p "$(dirname -- "$copy")"
        cp "$RUN_ALL" "$copy"
    done
    for copy in "${CERTIFY_COPIES[@]}"; do
        mkdir -p "$(dirname -- "$copy")"
        cp "$CERTIFY" "$copy"
    done
    sync_mirrors
    check_copies
}

case "$MODE" in
    --check) check_copies ;;
    --sync) sync_copies ;;
    *) printf 'usage: %s [--check|--sync]\n' "$0" >&2; exit 2 ;;
esac