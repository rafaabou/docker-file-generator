#!/usr/bin/env bash
# Local verification for the dockerfile-generator skill.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
ROOT="$(cd -- "$SCRIPT_DIR/.." && pwd -P)"

MODE="full"

usage() {
    cat <<'EOF'
dockerfile-generator verification

Usage:
  bash scripts/verify.sh [--syntax-only] [--help]

Options:
  --syntax-only   Run bash -n on every shell script; skip the smoke suite
  -h, --help      Show this help
EOF
}

die() {
    echo "ERROR: $*" >&2
    exit 1
}

while [ "$#" -gt 0 ]; do
    case "$1" in
        -h|--help)
            usage
            exit 0
            ;;
        --syntax-only)
            MODE="syntax"
            shift
            ;;
        *)
            die "unknown option: $1 (try --help)"
            ;;
    esac
done

command -v bash >/dev/null 2>&1 || die "bash is required"
bash_major="${BASH_VERSINFO[0]:-0}"
bash_minor="${BASH_VERSINFO[1]:-0}"
if [ "$bash_major" -lt 4 ] || { [ "$bash_major" -eq 4 ] && [ "$bash_minor" -lt 4 ]; }; then
    die "bash 4.4+ required (found ${BASH_VERSION:-unknown}); on macOS try: brew install bash"
fi
[ -f "$ROOT/tests/smoke.sh" ] || die "missing tests/smoke.sh"

printf 'verifying skill at %s\n' "$ROOT"
printf 'bash: %s\n' "${BASH_VERSION:-unknown}"

scripts=0
while IFS= read -r script; do
    bash -n "$script" || die "syntax error: $script"
    scripts=$((scripts + 1))
done < <(find "$ROOT" -type f -name '*.sh' -print | sort)

[ "$scripts" -gt 0 ] || die "no shell scripts found"
printf 'syntax OK: %d shell script(s)\n' "$scripts"

if [ "$MODE" = "syntax" ]; then
    printf 'VERIFY OK (syntax only)\n'
    exit 0
fi

if ! deps_output="$(bash "$ROOT/scripts/generate.sh" --check-deps 2>&1)"; then
    printf '%s\n' "$deps_output" >&2
    die "runtime dependencies are missing; fix them before running the suite"
fi
printf 'dependencies OK\n'

printf '\nrunning smoke suite\n'
bash "$ROOT/tests/smoke.sh"

printf '\nVERIFY OK\n'
