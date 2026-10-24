#!/usr/bin/env bash
# Install the dockerfile-generator skill into an agent's native skills path.
set -euo pipefail

SKILL_NAME="dockerfile-generator"
SKILL_VERSION="1.2.0"

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
SKILL_DIR="$(cd -- "$SCRIPT_DIR/.." && pwd -P)"

PLATFORM=""
SCOPE="project"
PROJECT_ROOT="$PWD"
TARGET=""
LINK=0
FORCE=0
DRY_RUN=0
LIST=0
UNINSTALL=0

usage() {
    cat <<'EOF'
dockerfile-generator installer

Usage:
  bash scripts/install.sh --platform <name> [options]
  bash scripts/install.sh --platform <name> --uninstall [options]
  bash scripts/install.sh --list

Platforms:
  claude        Claude Code
  codex         OpenAI Codex
  cursor        Cursor
  copilot       GitHub Copilot (project scope only)
  antigravity   Google Antigravity
  devin         Devin Desktop (formerly Windsurf)
  opencode      OpenCode
  cline         Cline
  kiro          Kiro
  generic       Generic .agents/skills layout
  all           Every unique destination for the selected scope

Options:
  --scope project|global   Install scope (default: project)
  --project-root DIR       Repository root for project scope (default: PWD)
  --target DIR             Exact skill folder to install into or remove
  --link                   Create a symlink instead of copying
  --force                  Replace an existing destination
  --uninstall              Remove the skill from the selected destination
  --dry-run                Print actions without writing
  --list                   Show every platform and destination
  -V, --version            Show installer version
  -h, --help               Show this help

Examples:
  bash scripts/install.sh --platform claude --scope project
  bash scripts/install.sh --platform opencode --scope global
  bash scripts/install.sh --platform all --scope project
  bash scripts/install.sh --platform codex \
    --target /repo/.agents/skills/dockerfile-generator
  bash scripts/install.sh --platform kiro --scope project --dry-run
  bash scripts/install.sh --platform claude --target ~/.claude/skills/dockerfile-generator --uninstall
EOF
}

die() {
    echo "ERROR: $*" >&2
    exit 1
}

normalize_platform() {
    case "$1" in
        claude|claude-code) echo "claude" ;;
        codex|openai-codex) echo "codex" ;;
        cursor) echo "cursor" ;;
        copilot|github-copilot) echo "copilot" ;;
        antigravity|google-antigravity) echo "antigravity" ;;
        devin|devin-desktop|windsurf) echo "devin" ;;
        opencode|open-code) echo "opencode" ;;
        cline) echo "cline" ;;
        kiro) echo "kiro" ;;
        generic|agents|agents-md) echo "generic" ;;
        all) echo "all" ;;
        *) return 1 ;;
    esac
}

# Prints the parent skills directory for a platform/scope pair. Returns 1 when
# the platform has no documented destination for that scope.
platform_path() {
    local platform="$1"
    local scope="$2"

    case "$platform:$scope" in
        claude:project) echo ".claude/skills" ;;
        claude:global) echo "$HOME/.claude/skills" ;;

        codex:project) echo ".agents/skills" ;;
        codex:global) echo "$HOME/.agents/skills" ;;

        cursor:project) echo ".cursor/skills" ;;
        cursor:global) echo "$HOME/.cursor/skills" ;;

        copilot:project) echo ".github/skills" ;;
        copilot:global) return 1 ;;

        antigravity:project) echo ".agents/skills" ;;
        antigravity:global) echo "$HOME/.gemini/config/skills" ;;

        devin:project) echo ".devin/skills" ;;
        devin:global) echo "$HOME/.codeium/windsurf/skills" ;;

        opencode:project) echo ".opencode/skills" ;;
        opencode:global) echo "${XDG_CONFIG_HOME:-$HOME/.config}/opencode/skills" ;;

        cline:project) echo ".cline/skills" ;;
        cline:global) echo "$HOME/.cline/skills" ;;

        kiro:project) echo ".kiro/skills" ;;
        kiro:global) echo "$HOME/.kiro/skills" ;;

        generic:project) echo ".agents/skills" ;;
        generic:global) echo "$HOME/.agents/skills" ;;

        *) return 1 ;;
    esac
}

platforms() {
    printf '%s\n' claude codex cursor copilot antigravity devin opencode cline kiro generic
}

list_destinations() {
    local platform scope path
    printf '%-14s %-8s %s\n' "PLATFORM" "SCOPE" "DESTINATION"
    printf '%-14s %-8s %s\n' "--------" "-----" "-----------"
    while IFS= read -r platform; do
        for scope in project global; do
            if path="$(platform_path "$platform" "$scope" 2>/dev/null)"; then
                printf '%-14s %-8s %s/%s\n' "$platform" "$scope" "$path" "$SKILL_NAME"
            else
                printf '%-14s %-8s %s\n' "$platform" "$scope" "(not officially supported)"
            fi
        done
    done < <(platforms)
}

# Resolve symlinks and ".." without relying on GNU realpath. Python is used when
# available because a destination often does not exist yet; the shell fallback
# resolves the longest existing prefix.
#
# The final path component is deliberately not resolved: it may be an existing
# symlink that we are about to replace or remove. Resolving it would make
# --force/--uninstall operate on the link target instead of the link itself.
canonicalize_path() {
    local path="$1"
    case "$path" in
        /*) ;;
        *) path="$PWD/$path" ;;
    esac

    while [ "$path" != "/" ] && [ "${path%/}" != "$path" ]; do
        path="${path%/}"
    done
    if [ "$path" = "/" ]; then
        printf '/\n'
        return 0
    fi

    if command -v python3 >/dev/null 2>&1; then
        if python3 - "$path" <<'PY'
import os
import sys

path = sys.argv[1]
parent, name = os.path.split(path)
if name in ("", ".", ".."):
    raise SystemExit(1)
print(os.path.join(os.path.realpath(parent), name))
PY
        then
            return 0
        fi
    fi

    local parent name suffix="" base
    parent="$(dirname -- "$path")"
    name="$(basename -- "$path")"
    case "$name" in
        ""|.|..) return 1 ;;
    esac

    while [ ! -e "$parent" ] && [ "$parent" != "/" ]; do
        base="$(basename -- "$parent")"
        suffix="/$base$suffix"
        parent="$(dirname -- "$parent")"
    done
    if [ -d "$parent" ]; then
        parent="$(cd -- "$parent" && pwd -P)"
    fi
    case "$parent" in
        /) printf '/%s%s\n' "${suffix:+${suffix#/}/}" "$name" ;;
        *) printf '%s%s/%s\n' "$parent" "$suffix" "$name" ;;
    esac
}

path_within() {
    case "$1" in
        "$2"|"$2"/*) return 0 ;;
        *) return 1 ;;
    esac
}

is_system_directory() {
    local path="$1"

    case "$path" in
        /|/Applications|/Library|/System|/Users|/Volumes|/bin|/boot|/cores|/dev|/etc|/home|/lib|/lib64|/media|/mnt|/opt|/private|/proc|/root|/run|/sbin|/snap|/srv|/sys|/tmp|/usr|/usr/local|/var)
            return 0
            ;;
    esac
    if [ -n "${HOME:-}" ] && [ "$path" = "$HOME" ]; then
        return 0
    fi
    return 1
}

is_protected_destination() {
    local dest="$1"
    local pwd_real

    if is_system_directory "$dest"; then
        return 0
    fi

    pwd_real="$(cd -- "$PWD" && pwd -P)"
    if [ "$dest" = "$pwd_real" ]; then
        return 0
    fi
    if [ -n "${PROJECT_ROOT:-}" ] && [ "$dest" = "$PROJECT_ROOT" ]; then
        return 0
    fi
    return 1
}

validate_destination() {
    local dest="$1"
    local src_real dest_real

    src_real="$(cd -- "$SKILL_DIR" && pwd -P)"
    if ! dest_real="$(canonicalize_path "$dest")"; then
        die "cannot resolve destination: $dest"
    fi
    if [ -z "$dest_real" ]; then
        die "cannot resolve destination: $dest"
    fi

    if is_protected_destination "$dest_real"; then
        die "refusing unsafe destination: $dest_real"
    fi
    if [ "$dest_real" = "$src_real" ]; then
        die "refusing to install over the skill source: $dest_real"
    fi
    if path_within "$dest_real" "$src_real"; then
        die "refusing destination inside the skill source: $dest_real"
    fi
    if path_within "$src_real" "$dest_real"; then
        die "refusing destination that contains the skill source: $dest_real"
    fi
    if [ -e "$dest_real" ] && [ ! -d "$dest_real" ] && [ ! -L "$dest_real" ]; then
        die "destination exists and is not a directory: $dest_real"
    fi

    printf '%s\n' "$dest_real"
}

install_copy() {
    local src="$1"
    local dest="$2"
    local parent
    local tmp
    local backup
    local exists=0

    parent="$(dirname -- "$dest")"
    if [ -e "$dest" ] || [ -L "$dest" ]; then
        exists=1
    fi

    if [ "$DRY_RUN" -eq 1 ]; then
        if [ "$exists" -eq 1 ]; then
            if [ "$FORCE" -eq 1 ]; then
                printf 'would replace: %s\n' "$dest"
            else
                printf 'would refuse to replace (use --force): %s\n' "$dest"
            fi
        fi
        if [ "$LINK" -eq 1 ]; then
            printf 'would link: %s -> %s\n' "$dest" "$src"
        else
            printf 'would copy: %s -> %s\n' "$src" "$dest"
        fi
        return 0
    fi

    if [ "$exists" -eq 1 ] && [ "$FORCE" -ne 1 ]; then
        die "destination exists: $dest (use --force to replace)"
    fi

    mkdir -p -- "$parent"

    if [ "$LINK" -eq 1 ]; then
        tmp="$parent/.${SKILL_NAME}.link.$$"
        rm -rf -- "$tmp"
        ln -s -- "$src" "$tmp" || die "failed to create symlink: $tmp"
        if [ "$exists" -eq 1 ]; then
            backup="$parent/.${SKILL_NAME}.old.$$"
            rm -rf -- "$backup"
            mv -- "$dest" "$backup" || {
                rm -rf -- "$tmp"
                die "failed to move existing destination: $dest"
            }
            if ! mv -- "$tmp" "$dest"; then
                mv -- "$backup" "$dest" 2>/dev/null || true
                die "failed to install symlink: $dest"
            fi
            rm -rf -- "$backup"
        else
            mv -- "$tmp" "$dest" || {
                rm -rf -- "$tmp"
                die "failed to install symlink: $dest"
            }
        fi
        return 0
    fi

    tmp="$(mktemp -d "$parent/.${SKILL_NAME}.tmp.XXXXXX")" || die "cannot create temporary directory in $parent"
    if ! tar -C "$src" \
        --exclude='.git' \
        --exclude='__pycache__' \
        --exclude='*.py[cod]' \
        --exclude='tests/tmp' \
        --exclude='*.log' \
        -cf - . | tar -C "$tmp" -xf -; then
        rm -rf -- "$tmp"
        die "failed to copy skill files into $tmp"
    fi

    if [ ! -f "$tmp/SKILL.md" ] || [ ! -f "$tmp/vendor/create-dockerfile.sh" ]; then
        rm -rf -- "$tmp"
        die "copied skill is incomplete (SKILL.md or vendor/create-dockerfile.sh missing)"
    fi

    if [ "$exists" -eq 1 ]; then
        backup="$parent/.${SKILL_NAME}.old.$$"
        rm -rf -- "$backup"
        mv -- "$dest" "$backup" || {
            rm -rf -- "$tmp"
            die "failed to move existing destination: $dest"
        }
        if ! mv -- "$tmp" "$dest"; then
            mv -- "$backup" "$dest" 2>/dev/null || true
            rm -rf -- "$tmp"
            die "failed to install: $dest"
        fi
        rm -rf -- "$backup"
    else
        mv -- "$tmp" "$dest" || {
            rm -rf -- "$tmp"
            die "failed to install: $dest"
        }
    fi
}

install_one() {
    local platform="$1"
    local dest="$2"
    local dest_real

    if ! dest_real="$(validate_destination "$dest")"; then
        exit 1
    fi

    printf 'Installing %s %s for %s (%s) -> %s\n' \
        "$SKILL_NAME" "$SKILL_VERSION" "$platform" "$SCOPE" "$dest_real"

    if [ "$LINK" -eq 1 ]; then
        echo "Mode: symlink"
    else
        echo "Mode: copy"
    fi

    install_copy "$SKILL_DIR" "$dest_real"

    if [ "$DRY_RUN" -eq 0 ]; then
        [ -f "$dest_real/SKILL.md" ] || die "install verification failed: $dest_real/SKILL.md missing"
        [ -f "$dest_real/vendor/create-dockerfile.sh" ] || die "install verification failed: $dest_real/vendor/create-dockerfile.sh missing"
        printf 'Installed: %s\n' "$dest_real"
    else
        printf 'Dry run complete: %s\n' "$dest_real"
    fi
}

uninstall_one() {
    local dest="$1"
    local dest_real

    if ! dest_real="$(validate_destination "$dest")"; then
        exit 1
    fi

    if [ ! -e "$dest_real" ] && [ ! -L "$dest_real" ]; then
        printf 'Not installed: %s\n' "$dest_real"
        return 0
    fi

    if [ "$FORCE" -ne 1 ]; then
        if [ ! -f "$dest_real/SKILL.md" ] || ! grep -q '^name: dockerfile-generator$' "$dest_real/SKILL.md" 2>/dev/null; then
            die "refusing to remove $dest_real: not a dockerfile-generator skill (use --force)"
        fi
    fi

    if [ "$DRY_RUN" -eq 1 ]; then
        printf 'would remove: %s\n' "$dest_real"
        return 0
    fi

    if [ -L "$dest_real" ]; then
        rm -f -- "$dest_real" || die "failed to remove symlink: $dest_real"
    else
        rm -rf -- "$dest_real" || die "failed to remove: $dest_real"
    fi
    printf 'Removed: %s\n' "$dest_real"
}

ALL_PLATFORMS=()
ALL_DESTS=()

prepare_all() {
    local platform
    local path
    local dest
    local dest_real
    local seen=""

    ALL_PLATFORMS=()
    ALL_DESTS=()

    while IFS= read -r platform; do
        if ! path="$(platform_path "$platform" "$SCOPE" 2>/dev/null)"; then
            if [ "$platform" = "copilot" ] && [ "$SCOPE" = "global" ]; then
                printf 'Skipping copilot: no official global skills path; use --scope project.\n' >&2
            else
                printf 'Skipping %s: no destination for %s scope.\n' "$platform" "$SCOPE" >&2
            fi
            continue
        fi

        if [ "$SCOPE" = "project" ]; then
            dest="$PROJECT_ROOT/$path/$SKILL_NAME"
        else
            dest="$path/$SKILL_NAME"
        fi

        if ! dest_real="$(validate_destination "$dest")"; then
            exit 1
        fi

        case "|$seen|" in
            *"|$dest_real|"*) continue ;;
        esac
        seen="$seen|$dest_real"
        ALL_PLATFORMS+=("$platform")
        ALL_DESTS+=("$dest_real")
    done < <(platforms)
}

check_all_conflicts() {
    if [ "$DRY_RUN" -eq 1 ] || [ "$FORCE" -eq 1 ] || [ "$UNINSTALL" -eq 1 ]; then
        return 0
    fi

    local dest
    local conflicts=()
    for dest in "${ALL_DESTS[@]}"; do
        if [ -e "$dest" ] || [ -L "$dest" ]; then
            conflicts+=("$dest")
        fi
    done

    if [ "${#conflicts[@]}" -gt 0 ]; then
        printf 'ERROR: destination(s) already exist:\n' >&2
        printf '  %s\n' "${conflicts[@]}" >&2
        die "use --force to replace all destinations (no files were changed)"
    fi
}

while [ "$#" -gt 0 ]; do
    case "$1" in
        -h|--help)
            usage
            exit 0
            ;;
        -V|--version)
            printf '%s installer %s\n' "$SKILL_NAME" "$SKILL_VERSION"
            exit 0
            ;;
        --list)
            LIST=1
            shift
            ;;
        --platform)
            [ "$#" -ge 2 ] || die "--platform requires a value"
            PLATFORM="$2"
            shift 2
            ;;
        --platform=*)
            PLATFORM="${1#*=}"
            shift
            ;;
        --scope)
            [ "$#" -ge 2 ] || die "--scope requires project or global"
            SCOPE="$2"
            shift 2
            ;;
        --scope=*)
            SCOPE="${1#*=}"
            shift
            ;;
        --project-root)
            [ "$#" -ge 2 ] || die "--project-root requires a directory"
            PROJECT_ROOT="$2"
            shift 2
            ;;
        --project-root=*)
            PROJECT_ROOT="${1#*=}"
            shift
            ;;
        --target)
            [ "$#" -ge 2 ] || die "--target requires a directory"
            TARGET="$2"
            shift 2
            ;;
        --target=*)
            TARGET="${1#*=}"
            [ -n "$TARGET" ] || die "--target requires a directory"
            shift
            ;;
        --link)
            LINK=1
            shift
            ;;
        --force)
            FORCE=1
            shift
            ;;
        --uninstall)
            UNINSTALL=1
            shift
            ;;
        --dry-run)
            DRY_RUN=1
            shift
            ;;
        -*)
            die "unknown option: $1 (try --help)"
            ;;
        *)
            die "unexpected argument: $1 (try --help)"
            ;;
    esac
done

if [ "$LIST" -eq 1 ]; then
    list_destinations
    exit 0
fi

[ -n "$PLATFORM" ] || die "--platform is required (try --help)"
[ "$SCOPE" = "project" ] || [ "$SCOPE" = "global" ] || die "--scope must be project or global"

NORMALIZED="$(normalize_platform "$PLATFORM")" || die "unknown platform: $PLATFORM (try --help)"
[ -d "$SKILL_DIR/vendor" ] || die "vendor runtime missing: $SKILL_DIR/vendor"
[ -f "$SKILL_DIR/SKILL.md" ] || die "SKILL.md missing: $SKILL_DIR/SKILL.md"

if [ "$UNINSTALL" -eq 1 ] && [ "$LINK" -eq 1 ]; then
    die "--uninstall cannot be combined with --link"
fi
if [ -n "$TARGET" ] && [ "$NORMALIZED" = "all" ]; then
    die "--target cannot be combined with --platform all"
fi
if [ -n "$TARGET" ] && [ "$SCOPE" = "global" ]; then
    die "--target is an exact path; do not combine it with --scope global"
fi

if [ "$SCOPE" = "project" ] && [ -z "$TARGET" ]; then
    [ -d "$PROJECT_ROOT" ] || die "project root is not a directory: $PROJECT_ROOT"
    PROJECT_ROOT="$(cd -- "$PROJECT_ROOT" && pwd -P)"
    if is_system_directory "$PROJECT_ROOT"; then
        die "refusing unsafe project root: $PROJECT_ROOT (use --scope global for a user-level install)"
    fi
fi
if [ "$SCOPE" = "global" ] && [ "$PROJECT_ROOT" != "$PWD" ]; then
    die "--project-root only applies to --scope project"
fi

if [ -n "$TARGET" ]; then
    # Resolve a relative target against the invocation directory, not against a
    # project root that may not exist yet.
    case "$TARGET" in
        /*) DEST="$TARGET" ;;
        *) DEST="$PWD/$TARGET" ;;
    esac
    if [ "$UNINSTALL" -eq 1 ]; then
        uninstall_one "$DEST"
    else
        install_one "$NORMALIZED" "$DEST"
    fi
    exit 0
fi

if [ "$NORMALIZED" = "all" ]; then
    prepare_all
    if [ "$UNINSTALL" -eq 1 ]; then
        for i in "${!ALL_DESTS[@]}"; do
            uninstall_one "${ALL_DESTS[$i]}"
        done
        exit 0
    fi

    check_all_conflicts
    for i in "${!ALL_DESTS[@]}"; do
        install_one "${ALL_PLATFORMS[$i]}" "${ALL_DESTS[$i]}"
    done
    exit 0
fi

if ! path="$(platform_path "$NORMALIZED" "$SCOPE" 2>/dev/null)"; then
    if [ "$NORMALIZED" = "copilot" ] && [ "$SCOPE" = "global" ]; then
        die "GitHub Copilot has no official global skills path; use --scope project or --target"
    fi
    die "no $SCOPE destination for platform: $NORMALIZED"
fi

if [ "$SCOPE" = "project" ]; then
    DEST="$PROJECT_ROOT/$path/$SKILL_NAME"
else
    DEST="$path/$SKILL_NAME"
fi

if [ "$UNINSTALL" -eq 1 ]; then
    uninstall_one "$DEST"
else
    install_one "$NORMALIZED" "$DEST"
fi
