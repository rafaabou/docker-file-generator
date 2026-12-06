#!/usr/bin/env bash
# Portable entry point for the dockerfile-generator skill.
#
# This wrapper validates the local runtime, resolves the project directory, and
# forwards generation flags to the vendored create-dockerfile.sh compatibility
# wrapper. It deliberately stays thin: the upstream wrapper owns detection,
# routing, output names, and exit codes.
set -euo pipefail

SKILL_NAME="dockerfile-generator"
SKILL_VERSION="1.2.0"
UPSTREAM_VERSION="0.1.0"

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
SKILL_DIR="$(cd -- "$SCRIPT_DIR/.." && pwd -P)"

# Allow an explicit runtime checkout during development. The default is the
# self-contained snapshot that ships with the skill.
if [ -n "${DOCKERFILE_GENERATOR_HOME:-}" ]; then
    if ! GENERATOR_ROOT="$(cd -- "$DOCKERFILE_GENERATOR_HOME" 2>/dev/null && pwd -P)"; then
        echo "ERROR: DOCKERFILE_GENERATOR_HOME is not a directory: $DOCKERFILE_GENERATOR_HOME" >&2
        exit 1
    fi
else
    GENERATOR_ROOT="$SKILL_DIR/vendor"
fi
GENERATOR="$GENERATOR_ROOT/create-dockerfile.sh"

usage() {
    cat <<'EOF'
dockerfile-generator - generate production Dockerfiles from a project tree

Usage:
  bash scripts/generate.sh [options] [project-dir]

Project selection:
  DIR, --project DIR       Project directory (default: current directory)

Skill options:
  --check-deps             Check required and optional runtime dependencies
  --upstream-help          Show the vendored generator's full help
  --backup                 Back up existing generated files before writing (default)
  --no-backup              Do not back up existing generated files
  --no-clobber             Refuse to overwrite existing generated files
  -V, --version            Show the skill version
  -h, --help               Show this help

Generator options (forwarded):
  --dry-run                Detect and print without writing files
  --no-dockerfile-2        Write only Dockerfile
  --fast                   Skip Docker build and hadolint checks
  --compose                Also write compose.yaml
  --all                    Monorepo: one Dockerfile per app
  --check                  Verify Dockerfile matches detection
  --init                   Write a starter dockerfile.conf
  --config FILE            Use a specific configuration file
  --no-config              Ignore all configuration files
  --validate-config        Validate configuration and stop
  --print-config           Print the resolved configuration as JSON
  --explain KEY            Explain one resolved option
  --                       End wrapper parsing; forward remaining flags and
                           accept at most one positional project directory

Examples:
  bash scripts/generate.sh --dry-run
  bash scripts/generate.sh --project ~/src/app --no-dockerfile-2 --fast
  bash scripts/generate.sh ~/src/app --compose
  bash scripts/generate.sh --project ~/src/mono --all

Notes:
  * --all cannot be combined with --compose.
  * --dry-run and --check cannot be combined.
  * --no-dockerfile-2 is the fastest path for Dockerfile-only work.
  * Existing generated files are copied to a per-project state directory before
    they are overwritten. Use --no-backup to skip that safety copy.
  * --no-clobber turns overwrite into a hard error instead.
  * --check compares key Dockerfile instruction groups, not every line; use git
    diff for a full content review.
  * The wrapper propagates the generator's exit code (2 from --check means no
    baseline exists yet).
EOF
}

die() {
    echo "ERROR: $*" >&2
    exit 1
}

check_required_deps() {
    local ok=1

    if ! command -v python3 >/dev/null 2>&1; then
        echo "[MISSING] python3 (3.10+ required)" >&2
        ok=0
    fi

    local bash_major="${BASH_VERSINFO[0]:-0}"
    local bash_minor="${BASH_VERSINFO[1]:-0}"
    if [ "$bash_major" -lt 4 ] || { [ "$bash_major" -eq 4 ] && [ "$bash_minor" -lt 4 ]; }; then
        echo "[MISSING] bash 4.4+ required (found ${BASH_VERSION:-unknown})" >&2
        ok=0
    fi

    if [ ! -f "$GENERATOR" ]; then
        echo "[MISSING] vendored runtime: $GENERATOR" >&2
        echo "          Set DOCKERFILE_GENERATOR_HOME to an upstream checkout if needed." >&2
        ok=0
    fi

    if command -v python3 >/dev/null 2>&1; then
        if ! python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then
            echo "[MISSING] python3 3.10+ required (found $(python3 -V 2>&1))" >&2
            ok=0
        fi

        local package_issues
        package_issues="$(python3 - <<'PY'
import importlib.util
import re

wanted = {
    "click": ("click", (8, 1), (9, 0)),
    "yaml": ("PyYAML", (6, 0), (7, 0)),
    "jinja2": ("Jinja2", (3, 1), (4, 0)),
}


def key(value):
    parts = [int(part) for part in re.findall(r"\d+", value)[:3]]
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts[:3])


try:
    from importlib import metadata
except ImportError:  # pragma: no cover - Python 3.10 always has it
    metadata = None

issues = []
for module, (distribution, low, high) in wanted.items():
    if importlib.util.find_spec(module) is None:
        issues.append(f"{distribution} (missing)")
        continue
    version = ""
    if metadata is not None:
        try:
            version = metadata.version(distribution)
        except metadata.PackageNotFoundError:
            version = ""
    if not version:
        try:
            version = getattr(__import__(module), "__version__", "")
        except Exception:
            version = ""
    if version and not (low <= key(version) < high):
        issues.append(f"{distribution} {version} (need >={low[0]}.{low[1]},<{high[0]})")
print("\n".join(issues))
PY
)"
        if [ -n "$package_issues" ]; then
            local issue
            while IFS= read -r issue; do
                [ -n "$issue" ] || continue
                echo "[MISSING] Python package: $issue" >&2
            done <<<"$package_issues"
            echo "          python3 -m pip install -r \"$SKILL_DIR/requirements.txt\"" >&2
            ok=0
        fi
    fi

    if [ "$ok" -eq 1 ]; then
        return 0
    fi
    return 1
}

report_optional_deps() {
    local tool
    for tool in docker hadolint shellcheck git; do
        if command -v "$tool" >/dev/null 2>&1; then
            printf '[optional] %-10s %s\n' "$tool" "$(command -v "$tool")"
        else
            printf '[optional] %-10s missing (skipped)\n' "$tool"
        fi
    done
}

version() {
    printf '%s %s (upstream %s)\n' \
        "$SKILL_NAME" "$SKILL_VERSION" "$UPSTREAM_VERSION"
}

PROJECT=""
PASSTHROUGH=()
CHECK_DEPS_ONLY=0
BACKUP=1
NOCLOBBER=0

while [ "$#" -gt 0 ]; do
    case "$1" in
        -h|--help)
            usage
            exit 0
            ;;
        -V|--version)
            version
            exit 0
            ;;
        --check-deps)
            CHECK_DEPS_ONLY=1
            shift
            ;;
        --upstream-help)
            [ -f "$GENERATOR" ] || die "vendored runtime missing: $GENERATOR"
            exec bash "$GENERATOR" --help
            ;;
        --backup)
            BACKUP=1
            shift
            ;;
        --no-backup)
            BACKUP=0
            shift
            ;;
        --no-clobber)
            NOCLOBBER=1
            shift
            ;;
        --project)
            [ "$#" -ge 2 ] || die "--project requires a directory"
            PROJECT="$2"
            shift 2
            ;;
        --project=*)
            PROJECT="${1#*=}"
            [ -n "$PROJECT" ] || die "--project requires a directory"
            shift
            ;;
        --)
            shift
            while [ "$#" -gt 0 ]; do
                case "$1" in
                    -*) PASSTHROUGH+=("$1") ;;
                    *)
                        if [ -z "$PROJECT" ]; then
                            PROJECT="$1"
                        else
                            die "unexpected argument: $1"
                        fi
                        ;;
                esac
                shift
            done
            ;;
        -*)
            case "$1" in
                --config|--explain)
                    [ "$#" -ge 2 ] || die "$1 requires a value"
                    PASSTHROUGH+=("$1" "$2")
                    shift 2
                    ;;
                *)
                    PASSTHROUGH+=("$1")
                    shift
                    ;;
            esac
            ;;
        *)
            if [ -z "$PROJECT" ]; then
                PROJECT="$1"
            else
                die "unexpected argument: $1"
            fi
            shift
            ;;
    esac
done

if [ "$CHECK_DEPS_ONLY" -eq 1 ]; then
    if check_required_deps; then
        echo "[OK] required dependencies are available"
        if command -v python3 >/dev/null 2>&1; then
            echo "[OK] python3 $(python3 -V 2>&1 | awk '{print $2}')"
        fi
        report_optional_deps
        exit 0
    fi
    report_optional_deps
    exit 1
fi

PROJECT="${PROJECT:-$PWD}"
[ -d "$PROJECT" ] || die "not a directory: $PROJECT"
PROJECT="$(cd -- "$PROJECT" && pwd)"

if ! check_required_deps; then
    echo "Run 'bash \"$0\" --check-deps' for details." >&2
    exit 1
fi

has_passthrough_flag() {
    local want="$1"
    local arg
    for arg in "${PASSTHROUGH[@]}"; do
        if [ "$arg" = "$want" ]; then
            return 0
        fi
    done
    return 1
}

WRITES_FILES=1
for _arg in "${PASSTHROUGH[@]}"; do
    case "$_arg" in
        --dry-run|--check|--print-config|--validate-config|--explain)
            WRITES_FILES=0
            ;;
    esac
done

OUTPUT_FILES=()

collect_output_files() {
    OUTPUT_FILES=()
    local file

    if has_passthrough_flag --all; then
        for file in \
            "$PROJECT"/*Dockerfile \
            "$PROJECT"/*Dockerfile.release \
            "$PROJECT"/*.dockerignore \
            "$PROJECT"/*Dockerfile.release.dockerignore \
            "$PROJECT"/.dockerignore \
            "$PROJECT"/Dockerfile.release.dockerignore; do
            if [ -f "$file" ]; then
                OUTPUT_FILES+=("$file")
            fi
        done
    else
        for file in Dockerfile Dockerfile.release .dockerignore .dockerignore Dockerfile.release.dockerignore compose.yaml; do
            if [ -f "$PROJECT/$file" ]; then
                OUTPUT_FILES+=("$PROJECT/$file")
            fi
        done
        if has_passthrough_flag --init && [ -f "$PROJECT/dockerfile.conf" ]; then
            OUTPUT_FILES+=("$PROJECT/dockerfile.conf")
        fi
    fi
}

check_no_clobber() {
    if [ "$NOCLOBBER" -ne 1 ] || [ "$WRITES_FILES" -ne 1 ]; then
        return 0
    fi

    collect_output_files
    if [ "${#OUTPUT_FILES[@]}" -eq 0 ]; then
        return 0
    fi

    {
        printf 'ERROR: refusing to overwrite existing generated files (--no-clobber):\n'
        printf '  %s\n' "${OUTPUT_FILES[@]}"
        printf 'Remove or back up the files, or rerun without --no-clobber.\n'
    } >&2
    exit 1
}

backup_outputs() {
    if [ "$BACKUP" -ne 1 ] || [ "$WRITES_FILES" -ne 1 ]; then
        return 0
    fi

    collect_output_files
    if [ "${#OUTPUT_FILES[@]}" -eq 0 ]; then
        return 0
    fi

    local state_root
    local key
    local stamp
    local backup_dir
    local file

    state_root="${XDG_STATE_HOME:-${HOME:-/tmp}/.local/state}"
    key="$(printf '%s' "$PROJECT" | cksum | awk '{print $1}')"
    stamp="$(date +%Y%m%d-%H%M%S)-$$"
    backup_dir="$state_root/dockerfile-generator/backups/$key/$stamp"

    mkdir -p -- "$backup_dir" || die "cannot create backup directory: $backup_dir"
    for file in "${OUTPUT_FILES[@]}"; do
        cp -p -- "$file" "$backup_dir/$(basename -- "$file")" || die "failed to back up: $file"
    done
    printf '[dockerfile-generator] backup: %s\n' "$backup_dir"
}

check_no_clobber
backup_outputs

printf '[dockerfile-generator] project: %s\n' "$PROJECT"
printf '[dockerfile-generator] runtime: %s\n' "$GENERATOR"
printf '[dockerfile-generator] invoking: create-dockerfile.sh'
if [ "${#PASSTHROUGH[@]}" -gt 0 ]; then
    printf ' %q' "${PASSTHROUGH[@]}"
fi
printf ' %q\n' "$PROJECT"

rc=0
if [ "${#PASSTHROUGH[@]}" -gt 0 ]; then
    ( cd -- "$PROJECT" && bash "$GENERATOR" "${PASSTHROUGH[@]}" "$PROJECT" ) || rc=$?
else
    ( cd -- "$PROJECT" && bash "$GENERATOR" "$PROJECT" ) || rc=$?
fi

if [ "$rc" -eq 0 ]; then
    echo "[dockerfile-generator] PASS (exit 0)"
else
    if [ "$rc" -eq 2 ] && has_passthrough_flag --check; then
        echo "[dockerfile-generator] CHECK: no Dockerfile baseline; run once without --check first." >&2
    fi
    echo "[dockerfile-generator] FAIL (exit $rc)" >&2
fi
exit "$rc"
