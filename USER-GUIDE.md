# Docker File Generator

Language Support - Complete command reference for 15 supported languages and targets

**At a glance — 15 supported languages and targets:** Python · Go · Node.js · Rust · Java · Kotlin · Ruby · C# · PHP · Swift · Scala · Elixir · Clojure · Haskell · SPA frameworks

Complete command reference for users and contributors. If containers are new to
you, start with [docs/GETTING-STARTED.md](docs/GETTING-STARTED.md). Every command
below is executed against the CLI by the repository test suite.

## Supported languages and targets

This guide explains every important command in this project.

Docker File Generator supports 15 languages and targets:

1. Python
2. Go
3. Node.js
4. Rust
5. Java
6. Kotlin
7. Ruby
8. C#
9. PHP
10. Swift
11. Scala
12. Elixir
13. Clojure
14. Haskell
15. SPA frameworks: Vue, Vite, and React-style frontend apps

## 0. Quick start with a tiny example

Create a small Python project:

```bash
mkdir -p ~/my-app
cd ~/my-app
printf 'fastapi==0.115.0\nuvicorn==0.32.0\n' > requirements.txt
cat > main.py <<'EOF'
from fastapi import FastAPI

app = FastAPI(__name__)

@app.get("/health")
def health():
    return "ok"
EOF
```

Run the generator from this repository root on the example project:

```bash
cd /path/to/docker-file-generator
bash ./create-dockerfile.sh ~/my-app --no-dockerfile-2 --fast
```

Expected console end:

```text
[PASS] Framework: fastapi
...
DOCKERFILE CONTENT (Dockerfile)
...
SUMMARY
  Language:     python
  Port:         5001
  Health:       /health
```

Back in the example project, build and run:

```bash
cd ~/my-app
docker build -t my-app:1 -f Dockerfile .
docker run --rm -p 5001:5001 my-app:1
curl -s localhost:5001/health
```

From the repository root, inspect it:

```bash
python3 -m docker_file_generator config show ~/my-app
python3 -m docker_file_generator explain defaults.port ~/my-app
```

Same from the repository root, add YAML configuration only to override detection:

```bash
python3 -m docker_file_generator init ~/my-app
# edit ~/my-app/dockerfile.yaml, then:
python3 -m docker_file_generator validate ~/my-app
python3 -m docker_file_generator generate ~/my-app --no-dockerfile-2 --fast
```

## 0b. Prerequisites

Install only what you want to use. The generator itself needs `bash` and the
usual Linux tools; `docker`, `hadolint`, `shellcheck`, and `git` unlock the
extra checks shown during generation.

```bash
sudo apt update
sudo apt install -y bash docker.io docker-compose-plugin git curl util-linux shellcheck
sudo apt install -y python3-yaml python3-jinja2 python3-click

# hadolint, latest release:
sudo wget -O /usr/local/bin/hadolint \
  https://github.com/hadolint/hadolint/releases/download/v2.15.1/hadolint-Linux-x86_64
sudo chmod +x /usr/local/bin/hadolint
```

Check:

```bash
bash --version && docker --version && hadolint --version && shellcheck --version && flock --version
python3 -c "import yaml, jinja2, click; print('python deps ok')"
```

`docker`, `hadolint`, `shellcheck`, and `git` are optional: without them the
generator still runs, but the matching checks are skipped or blank.

## 1. Important files

The project is here:

```text
/path/to/docker-file-generator/
```

Use this file for normal projects:

```text
./create-dockerfile.sh
```

The Python CLI (same generator, Click interface):

```text
./docker_file_generator/
./config/defaults.yaml
./docs/CONFIGURATION.md
./docs/RESOLVED-EXAMPLE.json
```

The Bash renderer the wrapper falls back to:

```text
./bash-renderer/create-dockerfile-legacy.sh
```

The portable Agent Skill (self-contained; includes a generated runtime snapshot):

```text
./skills/dockerfile-generator/
```

Use these files for testing the generator:

```text
./tests/bash/run-all.sh
./tests/bash/certify-all.sh
./tests/bash/golden-corpus.sh
./tests/bash/sync-skill-vendor.sh
./tests/
```

Documentation files:

```text
./README.md
./CONTRIBUTING.md
./CHANGES.md
./docs/GETTING-STARTED.md
./docs/languages/
./docs/ANY-REPO-ANY-LANGUAGE.md
```

## 2. Generate Dockerfiles

There are two ways to generate: the **Bash wrapper** (normal entry point,
keeps working for every project) and the **Python CLI** (same generator,
direct Click interface). Both produce the same Dockerfile files. The wrapper
routes Dockerfile-only runs to the Python plugins for all 15 targets;
Dockerfile.release, `--compose`, `--check` and `--all` go to the Bash renderer
behind `bash-renderer/`.

### 2a. Bash wrapper (recommended starting point)

Open a terminal and change to the generator checkout:

```bash
cd /path/to/docker-file-generator
```

Preview detection without writing files:

```bash
bash ./create-dockerfile.sh /path/to/your/project --dry-run
```

Generate the production source-build Dockerfile:

```bash
bash ./create-dockerfile.sh /path/to/your/project --no-dockerfile-2
```

Generate both source and release variants:

```bash
bash ./create-dockerfile.sh /path/to/your/project
```

Generate faster without Docker and hadolint checks:

```bash
bash ./create-dockerfile.sh /path/to/your/project --no-dockerfile-2 --fast
```

Show every option:

```bash
bash ./create-dockerfile.sh /path/to/your/project --help
```

### Generated files

After a normal run, look for:

```text
Dockerfile
Dockerfile.release
.dockerignore
Dockerfile.release.dockerignore
```

`Dockerfile.release` appears only when the project has usable release metadata.
`Dockerfile` is the normal production source-build path.

Generated files start with `# Generated by docker-file-generator`. If a
`Dockerfile` or `.dockerignore` already exists without that marker, generation
stops rather than overwrite your file. Re-run with `--force` to move it to
`Dockerfile.pre-dfg` / `.dockerignore.pre-dfg` first. `--legacy-names` also
writes the deprecated `Dockerfile-1` / `.dockerignore-1` aliases for scripts
that still read the old names.

### 2b. Python CLI (same generator, richer tooling)

From the generator checkout, run the same generation through the Click CLI:

```bash
cd <path-to-docker-file-generator>
python3 -m docker_file_generator generate /path/to/your/project --no-dockerfile-2 --fast
```

Preview only, without writing files:

```bash
python3 -m docker_file_generator generate /path/to/your/project --dry-run --no-dockerfile-2 --fast
```

Validate configuration before generating:

```bash
python3 -m docker_file_generator validate /path/to/your/project
python3 -m docker_file_generator validate /path/to/your/project --print-config
```

See which renderer will be used and why:

```bash
python3 -m docker_file_generator route /path/to/your/project
```

Flags map to the Bash wrapper: `--fast` skips docker/hadolint checks,
`--no-dockerfile-2` skips the release variant. `--multi-stage` turns the
generic fallback into a builder stage plus a minimal runtime stage; the
language targets already emit builder/runtime stages. `--compose`, `--check` and
`--all` are Bash-only modes: run them through `create-dockerfile.sh`. The
Python CLI declines those modes with exit code 20 instead of writing a partial
result.

### Multi-stage builds

A multi-stage Dockerfile builds in one image and runs from a smaller second
image. All 15 language targets already do this. For a project with no detected
language (the generic fallback), opt in with `--multi-stage`:

```bash
bash ./create-dockerfile.sh /path/to/your/project --no-dockerfile-2 --fast --multi-stage
```

```bash
python3 -m docker_file_generator generate /path/to/your/project --no-dockerfile-2 --multi-stage
```

The generated `Dockerfile` then has two `FROM` lines:

```dockerfile
FROM alpine:3.24.1 AS builder
...
FROM alpine:3.24.1 AS runtime
COPY --from=builder /app /app
...
```

Stage 1 sees the whole build context and installs build tools. Stage 2 copies
the finished `/app` into a small runtime image with `tini`, `wget` and CA
certificates. Your start command, port and healthcheck stay in the runtime
stage. Without `--multi-stage`, the generic fallback writes a single-stage
Dockerfile; existing language-target output is unchanged either way.

The flag is inherited by `--all` and works alongside Bash-owned modes such as
`--compose`. Because stage 2 copies `/app` from stage 1, keep secrets out of
the build context: the generated `.dockerignore` already excludes `.env` and
common secret files.

### Choosing between the wrapper and the CLI

| Use the wrapper when | Use the Python CLI when |
| --- | --- |
| You want the simplest command | You want `--print-config`, `route`, `explain` |
| You need `--compose`, `--check`, or `--all` | You want generated docs (`reference`, `config example`) |
| You call `create-dockerfile.sh` from scripts | You want strict config validation before generation |

Both accept `PORT=`, `HEALTH=`, `STOPSIGNAL=` and `COMPOSE_BIND=` from the
environment, and both read `dockerfile.yaml` / `dockerfile.conf` the same way.

### 2c. Agent Skill (Claude Code, Codex, Cursor, Copilot, ...)

The checkout also includes a portable Agent Skill at
`skills/dockerfile-generator/`. It works with Claude Code, OpenAI Codex, Cursor,
GitHub Copilot, Google Antigravity, Devin Desktop, OpenCode, Cline, Kiro, and a
generic `AGENTS.md` fallback. The package is self-contained: it includes
`SKILL.md`, an installer, references, a smoke suite, and a generated `vendor/`
snapshot of the generator.

Install the Python runtime once:

```bash
python3 -m pip install -r skills/dockerfile-generator/requirements.txt
```

List the supported destinations:

```bash
bash skills/dockerfile-generator/scripts/install.sh --list
```

Install for one agent in the current repository:

```bash
bash skills/dockerfile-generator/scripts/install.sh --platform opencode --scope project
```

Replace `opencode` with `claude`, `codex`, `cursor`, `copilot`, `antigravity`,
`devin`, `cline`, `kiro`, or `generic`. Use `--platform all --scope project` for
every unique project layout, or `--scope global` for a user-level install
(GitHub Copilot is project-only). Add `--dry-run` to preview, `--force` to
replace an existing install, or `--link` to symlink while developing.

Run the skill directly without installing it:

```bash
bash skills/dockerfile-generator/scripts/generate.sh \
  --project /path/to/your/project --no-dockerfile-2 --fast
```

See `skills/dockerfile-generator/README.md` for the full agent matrix, manual
install, and fallback adapters.

The skill's `vendor/` directory is generated from the root runtime. Update the
root files, then run:

```bash
bash tests/bash/sync-skill-vendor.sh --sync
```

## 3. Generate Compose

Generate a Compose file with detected backing services:

```bash
bash ./create-dockerfile.sh /path/to/your/project --compose --no-dockerfile-2
```

This creates:

```text
compose.yaml
.env
```

The generated `.env` is created with mode `0600`. It is not overwritten if it already exists.

Check the Compose file:

```bash
docker compose --env-file .env -f compose.yaml config -q
```

Start the application:

```bash
docker compose --env-file .env -f compose.yaml up -d --build
```

Show services:

```bash
docker compose --env-file .env -f compose.yaml ps
```

Show logs:

```bash
docker compose --env-file .env -f compose.yaml logs -f
```

Stop the application:

```bash
docker compose --env-file .env -f compose.yaml down
```

Application ports bind to `127.0.0.1` by default. Only expose them externally when you understand the risk:

```bash
COMPOSE_BIND=0.0.0.0 bash ./create-dockerfile.sh /path/to/your/project --compose --no-dockerfile-2
```

Do not put passwords in Dockerfile files. Put required secrets in `.env`, a secret manager, or the deployment platform.

## 4. Override detection

Override the port and health route when automatic detection is wrong:

```bash
PORT=8080 HEALTH=/health bash ./create-dockerfile.sh /path/to/your/project --no-dockerfile-2
```

Set a stop signal:

```bash
STOPSIGNAL=SIGTERM bash ./create-dockerfile.sh /path/to/your/project --no-dockerfile-2
```

Use the same values with Compose:

```bash
PORT=8080 HEALTH=/health COMPOSE_BIND=127.0.0.1 bash ./create-dockerfile.sh /path/to/your/project --compose --no-dockerfile-2
```

Create an editable configuration file:

```bash
bash ./create-dockerfile.sh /path/to/your/project --init --no-dockerfile-2
```

Edit the generated `dockerfile.conf`, then run again:

```bash
bash ./create-dockerfile.sh /path/to/your/project --no-dockerfile-2
```

The configuration file supports:

```text
PORT=8080
HEALTH=/health
STOPSIGNAL=SIGTERM
```

### YAML configuration (recommended)

`dockerfile.conf` still works. The native format is YAML, and it can express
everything the legacy file could plus images, frameworks and backing services:

```bash
cd <path-to-docker-file-generator>
python3 -m docker_file_generator init /path/to/your/project
```

That writes a commented starter file. Edit only what you want to change:

```yaml
schema:
  version: 1

defaults:
  port: 9100
  health: /ready
  health_start: 10s

images:
  python: python:3.12.4-alpine
  node: node:20-alpine

backing_services:
  postgres:
    image: postgres:16-alpine
    port: 5432
```

Validate before generating anything:

```bash
python3 -m docker_file_generator validate /path/to/your/project
python3 -m docker_file_generator generate /path/to/your/project --no-dockerfile-2 --fast
```

Validation is strict. A typo fails with the file and the line, before a single
output file is written:

```text
/path/to/your/project/dockerfile.yaml:4: unknown configuration key: defaults.prot
/path/to/your/project/dockerfile.yaml:5: project config for defaults.port: must be an integer
/path/to/your/project/dockerfile.yaml:6: project config for defaults.port must be <= 65535
```

Inspect what a value resolved to, and why:

```bash
python3 -m docker_file_generator explain defaults.port /path/to/your/project
python3 -m docker_file_generator config show /path/to/your/project
```

```json
{
  "key": "defaults.port",
  "value": "9100",
  "source": "project config",
  "source_path": "/path/to/your/project/dockerfile.yaml",
  "source_line": 4,
  "condition": "project config value from dockerfile.yaml",
  "explanation": "Fallback application port when detection finds no stronger signal.",
  "affects": ["EXPOSE", "healthcheck", "runtime command"],
  "result": "defaults.port affects EXPOSE, healthcheck, runtime command"
}
```

Secret-looking values are redacted in that output; the value is never printed.

Print the full option table and a worked example:

```bash
python3 -m docker_file_generator reference
python3 -m docker_file_generator config example .
```

Both are generated from the registry and checked into `docs/`.

Precedence, lowest to highest: registry defaults, `config/defaults.yaml`,
`dockerfile.conf` (only without a `dockerfile.yaml`), `dockerfile.yaml`,
environment variables, CLI flags.

### Which renderer runs

```bash
python3 -m docker_file_generator route /path/to/your/project
```

`python` means a plugin handles the Dockerfile path; `legacy` means the Bash
renderer does. Fifteen language targets are migrated for Dockerfile.
Dockerfile.release release downloads, `--compose`, `--check` and `--all` go straight
to the Bash renderer, so behaviour never depends on which path was taken.

## 5. Monorepos

Generate one Dockerfile for every detected application:

```bash
bash ./create-dockerfile.sh /path/to/your/project --all --no-dockerfile-2
```

`--all` and `--compose` cannot be used together. Run `--compose` separately inside each app directory.

Check all child projects:

```bash
bash ./create-dockerfile.sh /path/to/your/project --all --check
```

## 6. Extra Dockerfile instructions

Add an extra file:

```bash
EXTRA_COPY='COPY ca.crt /usr/local/share/ca-certificates/' bash ./create-dockerfile.sh /path/to/your/project --no-dockerfile-2
```

Add an extra build command:

```bash
EXTRA_RUN='RUN apk add --no-cache ffmpeg' bash ./create-dockerfile.sh /path/to/your/project --no-dockerfile-2
```

Add an allowed top-level instruction:

```bash
EXTRA_DIRECTIVES='SHELL ["/bin/bash", "-c"]' bash ./create-dockerfile.sh /path/to/your/project --no-dockerfile-2
```

Allowed directives are `ADD`, `ONBUILD`, `SHELL`, `STOPSIGNAL`, `LABEL`, `ENV`, `ARG`, `EXPOSE`, `VOLUME`, `WORKDIR`, `USER`, and `HEALTHCHECK`.

The generator does not automatically emit `ADD`.

## 7. Custom release downloads

Dockerfile.release can use a release URL:

```bash
D2_ASSET_URL='https://get.helm.sh/app-v$TAG-linux-$ARCH_SUBSTR.tar.gz' bash ./create-dockerfile.sh /path/to/your/project
```

Add a checksum URL:

```bash
D2_ASSET_SHA_URL='https://get.helm.sh/app-v$TAG-linux-$ARCH_SUBSTR.tar.gz.sha256' bash ./create-dockerfile.sh /path/to/your/project
```

Use a fixed release instead of the moving `latest` release whenever possible.

## 8. Build and run an image

Build `Dockerfile`:

```bash
docker build -f Dockerfile -t my-app:1 .
```

Run a web application on loopback:

```bash
docker run --rm -p 127.0.0.1:8080:8080 --env-file .env my-app:1
```

Run a CLI application:

```bash
docker run --rm my-app:1
```

Run in the background:

```bash
docker run -d --name my-app -p 127.0.0.1:8080:8080 --env-file .env my-app:1
```

Show logs:

```bash
docker logs -f my-app
```

Check a running container:

```bash
docker ps
```

Check health:

```bash
docker inspect --format '{{json .State.Health}}' my-app
```

Open a shell inside a running container:

```bash
docker exec -it my-app sh
```

Stop and remove the container:

```bash
docker rm -f my-app
```

## 9. Run the regression tests

Python-side tests (unit, CLI, detection parity, render parity, console parity,
migration matrix, generated docs) — 544 tests:

```bash
cd <path-to-docker-file-generator>
python3 -m pytest tests -q
```

Enforce the 99% coverage gate:

```bash
python3 -m pytest tests -q --cov=docker_file_generator --cov-fail-under=99
```

Agent Skill package verification (syntax + full smoke suite):

```bash
bash skills/dockerfile-generator/scripts/verify.sh
```

Agent Skill vendor parity:

```bash
bash tests/bash/sync-skill-vendor.sh --check
```

Whole-corpus parity against the Bash renderer, files and console output:

```bash
python3 tests/parity_corpus.py --corpus /tmp/fixtures/all --console
python3 tests/parity_corpus.py --corpus /tmp/fixtures/all --language node --report
```

Capture a fixture corpus to compare against:

```bash
KEEP_FIXTURES=/tmp/fixtures bash tests/bash/run-all.sh
```

Run the 306-case Bash compatibility suite:

```bash
bash ./tests/bash/run-all.sh
```

Run selected tests:

```bash
bash ./tests/bash/run-all.sh --filter 'python|php'
```

Run four workers:

```bash
bash ./tests/bash/run-all.sh --jobs 4
```

Run all external checks:

```bash
FULL=1 bash ./tests/bash/run-all.sh
```

Run the small real-image E2E suite:

```bash
E2E=1 bash ./tests/bash/run-all.sh
```

## 10. Run the 15-target certification

Certify every supported target:

```bash
bash ./tests/bash/certify-all.sh
```

Certify selected targets:

```bash
CERTIFY_TARGETS=python,ruby,php bash ./tests/bash/certify-all.sh
```

Keep all build logs:

```bash
CERTIFY_KEEP_WORK=1 bash ./tests/bash/certify-all.sh
```

Set a build timeout:

```bash
CERTIFY_BUILD_TIMEOUT=1800 bash ./tests/bash/certify-all.sh
```

Require Docker networking to be disabled:

```bash
CERTIFY_OFFLINE=1 bash ./tests/bash/certify-all.sh
```

Use a different generator copy:

```bash
CERTIFY_GENERATOR=/path/to/create-dockerfile.sh bash ./tests/bash/certify-all.sh
```

Probe the published container through a host address other than loopback (for
example when Docker runs inside a VM or DinD):

```bash
CERTIFY_HTTP_HOST=192.168.121.43 bash ./tests/bash/certify-all.sh
```

The default probe host is `127.0.0.1`; the script publishes container ports on
`0.0.0.0` whenever `CERTIFY_HTTP_HOST` is not a loopback address.

The certification result is a matrix with these columns:

```text
GEN BUILD RUN CHECK NONROOT RESULT
```

The current online functional result is 15/15 PASS.

Certify against a non-default resolved configuration (image, language and
backing-service overrides):

```bash
CERTIFY_CONFIG=tests/bash/configs/non-default.yaml \
  bash ./tests/bash/certify-all.sh
```

## 11. Static checks

Check Bash syntax:

```bash
bash -n ./create-dockerfile.sh
bash -n ./tests/bash/run-all.sh
bash -n ./tests/bash/certify-all.sh
```

Run ShellCheck when installed:

```bash
shellcheck -S warning ./create-dockerfile.sh
shellcheck -S warning ./tests/bash/run-all.sh
```

Run hadolint when installed:

```bash
hadolint Dockerfile
```

The project intentionally allows some hadolint warnings. Read each warning before changing a production image.

## 12. Security checks

The generator and its tests run offline. Image builds need network unless all dependencies and package indexes are already cached or vendored.

No vulnerability scanner is currently installed in this environment. When an approved scanner is installed, examples are:

```bash
trivy image my-app:1
```

```bash
docker scout cves my-app:1
```

Do not call an image production-ready only because it builds. Also run the application's own tests, dependency updates, secret scanning, backups, monitoring, and deployment rollback checks.

## 13. Troubleshooting

If generation fails, run the fast preview:

```bash
bash ./create-dockerfile.sh /path/to/your/project --dry-run --no-dockerfile-2
```

If generation differs from the expected result:

```bash
bash ./create-dockerfile.sh /path/to/your/project --check --no-dockerfile-2
```

If a container exits, inspect it:

```bash
docker ps -a
docker logs my-app
```

If the health check fails, test the endpoint from the host:

```bash
curl -i http://127.0.0.1:8080/health
```

If Compose fails, validate it:

```bash
docker compose --env-file .env -f compose.yaml config
```

If a test fails, keep its workspace and read the printed path. The harness keeps failed workspaces automatically.

## 14. Migration compatibility contract

The Bash renderer in `bash-renderer/` is the compatibility baseline. All 15 targets
are migrated for Dockerfile, and each plugin is verified against it byte for
byte - generated files and console output - by
`tests/test_cli_language_parity.py`:

```bash
python3 -m pytest tests/test_cli_language_parity.py -q
```

When no YAML file and no `dockerfile.conf` exist, Dockerfile generation is
byte-identical to the Bash baseline. Bash-owned modes (Dockerfile.release,
`--compose`, `--check`, `--all`) go straight to the Bash renderer without
changing project configuration.

The historical whole-corpus tool is still available:

```bash
python3 ./tests/parity_corpus.py --corpus /tmp/fixtures/all --console
```

It expects a directory of fixture projects. `golden-corpus.sh` writes a
checksum manifest of the regression outputs, not the fixture sources, so
`/tmp/fixtures/all` has to be populated separately.

Regenerate and verify the baseline corpus with:

```bash
bash ./tests/bash/golden-corpus.sh
```

The generated evidence file is:

```text
./tests/bash/golden/manifest.tsv
```

Never edit the manifest manually; it is generated from the current output.

## 15. Production checklist

Before deployment:

- Use `Dockerfile` unless the project intentionally publishes release assets.
- Pin the application version and dependencies.
- Keep secrets outside Docker build arguments and image layers.
- Use required environment variables for databases and queues.
- Keep `COMPOSE_BIND=127.0.0.1` unless remote access is required.
- Confirm the health route with `curl`.
- Confirm the image runs as a non-root user.
- Run the 306-case Bash suite and the 544-test Python suite (99% coverage gate).
- Run `certify-all.sh` when changing templates.
- Scan the final image with an approved vulnerability scanner.
- Test migrations, backups, monitoring, rollback, and resource limits.
