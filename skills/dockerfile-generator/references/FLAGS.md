# Flags and environment reference

This is the practical flag reference for the skill wrapper. For the historical
upstream help text, run:

```bash
bash scripts/generate.sh --upstream-help
```

## Skill wrapper options

| Option | Meaning |
| --- | --- |
| `DIR` / `--project DIR` | Project directory. Defaults to the current directory. |
| `--check-deps` | Check `bash` 4.4+, `python3` 3.10+, `click`, `PyYAML`, `Jinja2`, and the vendored runtime. Also reports optional tools and the detected Python version. |
| `--upstream-help` | Executes the vendored `create-dockerfile.sh --help`. |
| `--backup` | Back up existing generated files before writing (default). |
| `--no-backup` | Skip the automatic backup copy. |
| `--no-clobber` | Refuse to overwrite any existing generated file; exits `1` before writing. |
| `-V`, `--version` | Prints the skill and upstream snapshot versions. |
| `-h`, `--help` | Prints the skill wrapper help. |
| `--` | Ends wrapper parsing. Remaining flags are forwarded; one positional directory is still accepted as the project, and a second is rejected. |

## Generator flags

| Flag | Writes | Notes |
| --- | --- | --- |
| *(none)* | `Dockerfile`, `Dockerfile.release` where supported, `.dockerignore*` | Full default run. May invoke Docker/hadolint verification. |
| `--dry-run` | Nothing | Detect and print. Use before touching an existing project. |
| `--no-dockerfile-2` | `Dockerfile` + `.dockerignore` | Selects the Python plugin for all 15 targets. Best path for config/YAML features. |
| `--fast` | Same as selected mode | Skips Docker build and hadolint checks. |
| `--compose` | Also `compose.yaml` | App plus detected backing services, with health-gated `depends_on`. |
| `--all` | One Dockerfile set per app | Monorepo mode. Cannot be combined with `--compose`. |
| `--check` | Nothing | Verifies `Dockerfile` still matches detection. Exit `0` = clean, `1` = drift, `2` = no baseline. Cannot be combined with `--dry-run`. |
| `--init` | `dockerfile.conf` | Writes a starter config from detection. |
| `--config FILE` | Selected output | Loads a specific Python configuration file instead of `dockerfile.yaml`. |
| `--no-config` | Selected output | Ignores configuration files and uses registry defaults. |
| `--validate-config` | Nothing | Validates configuration and stops. |
| `--print-config` | Nothing | Prints the resolved configuration as JSON. |
| `--explain KEY` | Nothing | Explains one resolved option and stops. Example: `defaults.port`. |

### Python-routed flags

`--config`, `--no-config`, `--validate-config`, `--print-config`, and
`--explain` are Python CLI features. Combine them with `--no-dockerfile-2` so
the upstream wrapper selects the Python route:

```bash
bash scripts/generate.sh --project ~/src/app --no-dockerfile-2 --fast \
  --config dockerfile.yaml --print-config
```

Bash-owned modes (`--compose`, `--check`, `--all`) use the legacy renderer and
do not interpret those YAML-inspection flags. For those modes, use
`dockerfile.conf` and environment variables.

## Backups and overwrite protection

When a run will write files, the wrapper collects the existing output paths
before invoking the generator:

- normal mode: `Dockerfile`, `Dockerfile.release`, `.dockerignore`,
  `.dockerignore`, `Dockerfile.release.dockerignore`, `compose.yaml`, and
  `dockerfile.conf` when `--init` is used
- `--all` mode: matching `*.Dockerfile`, `*.Dockerfile.release`,
  `*.dockerignore`, `*Dockerfile.release.dockerignore`, and root `.dockerignore-*` files

It copies them to:

```text
${XDG_STATE_HOME:-$HOME/.local/state}/dockerfile-generator/backups/<project-key>/<timestamp>-<pid>/
```

and prints the directory as `[dockerfile-generator] backup: ...`. The project
key is a checksum of the resolved project path. The location is outside the
build context so it cannot be sent to Docker.

- `--backup` is the default; it is accepted explicitly for clarity.
- `--no-backup` skips the copy.
- `--no-clobber` fails before writing if any output already exists, unless the
  run is read-only (`--dry-run`, `--check`, `--print-config`,
  `--validate-config`, or `--explain`).

These flags do not change generator behavior; they only protect existing files.
Backups are not pruned automatically, so remove old timestamp directories
periodically.

### Monorepo output names

`--all` prefixes each output with the application directory name:

```text
frontend.Dockerfile
frontend.dockerignore
backend.Dockerfile
backend.dockerignore
```

Build with `docker build -f frontend.Dockerfile -t frontend:1 .`.

## Configuration precedence

Lowest to highest:

1. built-in registry defaults
2. `vendor/config/defaults.yaml`
3. `dockerfile.conf` (legacy, only when no `dockerfile.yaml` exists)
4. `dockerfile.yaml` in the project
5. environment variables
6. CLI flags

The Python configuration loader is strict: unknown keys, duplicate keys, wrong
types, and out-of-range values fail before files are written.

Minimal `dockerfile.yaml`:

```yaml
defaults:
  port: 9100
  health: /ready
images:
  python: python:3.12.4-alpine
backing_services:
  postgres:
    image: postgres:16-alpine
```

## Environment variables

| Variable | Effect |
| --- | --- |
| `PORT` | Override detected application port. Must be 1-65535. |
| `HEALTH` | Health endpoint path. Must start with `/`. |
| `STOPSIGNAL` | Container stop signal (`SIGTERM` or a number). |
| `COMPOSE_BIND` | Host bind for Compose ports: `127.0.0.1` (default), `0.0.0.0`, `::1`, or `::`. |
| `EXTRA_COPY` | Extra `COPY` line(s) for the build. |
| `EXTRA_RUN` | Extra `RUN` line(s) for the build. |
| `EXTRA_DIRECTIVES` | Extra allowlisted directives. |
| `D2_ASSET_URL` | Full release URL template for Dockerfile.release; supports `$TAG` and `$ARCH_SUBSTR`. |
| `D2_ASSET_SHA_URL` | Checksum URL for Dockerfile.release; first field is the SHA-256. |
| `DFG_WRAPPER` | Internal: set by the wrapper so `--all` re-enters routing. Do not set manually. |
| `DOCKERFILE_GENERATOR_HOME` | Skill wrapper only: use an upstream checkout instead of `vendor/`. |

### `EXTRA_DIRECTIVES` allowlist

Allowed: `ADD`, `ONBUILD`, `SHELL`, `STOPSIGNAL`, `LABEL`, `ENV`, `ARG`,
`EXPOSE`, `VOLUME`, `WORKDIR`, `USER`, `HEALTHCHECK`.

Rejected because they have dedicated paths: `FROM`, `RUN`, `COPY`, `CMD`,
`ENTRYPOINT`. Use `EXTRA_COPY`, `EXTRA_RUN`, or let detection emit them.

`ADD` is never emitted automatically; `COPY` is preferred for reproducible
builds. `MAINTAINER` is deprecated; use OCI `LABEL` metadata.

## Examples

```bash
SKILL_DIR=/path/to/dockerfile-generator

# Preview a Python app
bash "$SKILL_DIR/scripts/generate.sh" --project ~/src/api --dry-run

# Dockerfile only, no Docker checks
bash "$SKILL_DIR/scripts/generate.sh" --project ~/src/api \
  --no-dockerfile-2 --fast

# Full default output
bash "$SKILL_DIR/scripts/generate.sh" --project ~/src/api

# Compose with backing services
bash "$SKILL_DIR/scripts/generate.sh" --project ~/src/api --compose

# Verify an existing Dockerfile
bash "$SKILL_DIR/scripts/generate.sh" --project ~/src/api --check

# Refuse to overwrite generated files
bash "$SKILL_DIR/scripts/generate.sh" --project ~/src/api --no-clobber

# Monorepo
bash "$SKILL_DIR/scripts/generate.sh" --project ~/src/mono --all

# Config inspection without writing
bash "$SKILL_DIR/scripts/generate.sh" --project ~/src/api \
  --no-dockerfile-2 --print-config
```

## Exit behavior

The wrapper propagates the upstream exit code. `0` means success. The wrapper
also prints a `PASS` or `FAIL` line after the run.

For `--check` specifically:

| Exit | Meaning |
| --- | --- |
| `0` | No drift detected |
| `1` | Drift detected, or the check could not run |
| `2` | No `Dockerfile` baseline; generate once without `--check` |

The wrapper special-cases exit `2` and prints:

```text
[dockerfile-generator] CHECK: no Dockerfile baseline; run once without --check first.
```

`--check` compares only selected instruction groups (`FROM`, `EXPOSE`,
`HEALTHCHECK`, `ENTRYPOINT`, `CMD`, `USER`, `STOPSIGNAL`, `LABEL`, `VOLUME`,
`ARG`, `ENV`, `RUN`), OCI `LABEL` continuation lines, `.dockerignore`, and any
existing `Dockerfile.release` / `Dockerfile.release.dockerignore`. It ignores `COPY`, `WORKDIR`, and
comments. Use `git diff`, hadolint, and the project's tests for a full review.
