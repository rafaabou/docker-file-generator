#!/usr/bin/env bash
# sync-skill-vendor.sh - regenerate the Agent Skill's generated runtime snapshot.
#
# The repository root is the source of truth. The skill vendor/ directory is a
# generated, self-contained copy used when the skill is installed on its own.
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
SKILL="$ROOT/skills/dockerfile-generator"
VENDOR="$SKILL/vendor"
MODE="${1:---check}"

FILES=(
    "create-dockerfile.sh"
    "bash-renderer/create-dockerfile-legacy.sh"
    "config/defaults.yaml"
)
DIRS=(
    "docker_file_generator"
)

usage() {
    cat <<'EOF'
Usage: bash tests/bash/sync-skill-vendor.sh [--check|--sync]

  --check  Verify vendor/ matches the root runtime (default)
  --sync   Regenerate vendor/ from the root runtime
EOF
}

die() {
    printf 'ERROR: %s\n' "$*" >&2
    exit 1
}

hash_stream() {
    if command -v sha256sum >/dev/null 2>&1; then
        sha256sum
    else
        shasum -a 256
    fi
}

content_hash() {
    (
        cd "$VENDOR"
        find . -type f ! -name UPSTREAM.txt | LC_ALL=C sort | while IFS= read -r file; do
            sum="$(hash_stream < "$file" | awk '{print $1}')"
            printf '%s  %s\n' "$sum" "$file"
        done
    ) | hash_stream | awk '{print $1}'
}

write_upstream() {
    local version
    version="$(sed -nE 's/^__version__ = "([^"]+)"/\1/p' "$ROOT/docker_file_generator/__init__.py" | head -1)"
    [ -n "$version" ] || version="unknown"
    {
        printf 'Docker File Generator runtime snapshot\n'
        printf '======================================\n\n'
        printf 'Source:  https://github.com/rafaabou/docker-file-generator\n'
        printf 'Version: %s\n' "$version"
        printf 'Snapshot: %s\n' "$(date -u +%Y-%m-%d)"
        printf 'Content-SHA256: %s\n\n' "$(content_hash)"
        printf 'Included from upstream:\n\n'
        printf '  create-dockerfile.sh\n'
        printf '  docker_file_generator/           (runtime package, no tests)\n'
        printf '  bash-renderer/create-dockerfile-legacy.sh\n'
        printf '  config/defaults.yaml\n\n'
        printf 'Excluded from the snapshot:\n\n'
        printf '  tests/\n'
        printf '  tests/bash/\n'
        printf '  .github/\n'
        printf '  .git/\n'
        printf '  __pycache__/ and *.pyc\n'
        printf '  docs/ and USER-GUIDE.pdf\n'
        printf '  README.md and other repository documentation\n'
        printf '  pyproject.toml (the skill pins dependencies in requirements.txt)\n\n'
        printf 'Local patches: none. Runtime fixes are applied upstream and re-vendored.\n\n'
        printf 'License: MIT. See ../../LICENSE and ../../NOTICE.\n'
    } > "$VENDOR/UPSTREAM.txt"
}

sync_vendor() {
    local relative
    rm -rf "$VENDOR"
    mkdir -p "$VENDOR"
    for relative in "${FILES[@]}"; do
        mkdir -p "$VENDOR/$(dirname -- "$relative")"
        cp -p "$ROOT/$relative" "$VENDOR/$relative"
    done
    for relative in "${DIRS[@]}"; do
        tar -C "$ROOT" --exclude='__pycache__' --exclude='*.pyc' -cf - "$relative" \
            | tar -C "$VENDOR" -xf -
    done
    write_upstream
    printf 'SYNCED %s\n' "$VENDOR"
}

check_vendor() {
    local relative failed=0 recorded actual
    [ -d "$VENDOR" ] || {
        printf 'MISSING %s\n' "$VENDOR" >&2
        return 1
    }
    for relative in "${FILES[@]}"; do
        if [ ! -f "$VENDOR/$relative" ]; then
            printf 'MISSING %s\n' "$VENDOR/$relative" >&2
            failed=1
        elif ! cmp -s "$ROOT/$relative" "$VENDOR/$relative"; then
            printf 'DRIFT %s != %s\n' "$VENDOR/$relative" "$ROOT/$relative" >&2
            failed=1
        fi
    done
    for relative in "${DIRS[@]}"; do
        if [ ! -d "$VENDOR/$relative" ]; then
            printf 'MISSING %s\n' "$VENDOR/$relative" >&2
            failed=1
        elif ! diff -r -q -x '__pycache__' -x '*.pyc' "$ROOT/$relative" "$VENDOR/$relative" >&2; then
            printf 'DRIFT %s != %s\n' "$VENDOR/$relative" "$ROOT/$relative" >&2
            failed=1
        fi
    done
    recorded="$(sed -nE 's/^Content-SHA256: //p' "$VENDOR/UPSTREAM.txt" 2>/dev/null | head -1)"
    actual="$(content_hash)"
    if [ "$recorded" != "$actual" ]; then
        printf 'DRIFT vendor content hash: recorded=%s actual=%s\n' "${recorded:-missing}" "$actual" >&2
        failed=1
    fi
    [ "$failed" = "0" ] && printf 'SKILL VENDOR PARITY OK\n'
    return "$failed"
}

case "$MODE" in
    --check) check_vendor ;;
    --sync) sync_vendor ;;
    -h|--help) usage ;;
    *) usage >&2; exit 2 ;;
esac
