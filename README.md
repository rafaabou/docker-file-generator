# Docker File Generator

A language-detecting Dockerfile generator. From a project's marker files
(`go.mod`, `requirements.txt`, `Gemfile`, `pom.xml`, …), it writes
`Dockerfile` (build from source) and, where the target supports it,
`Dockerfile.release` (install from a package registry), plus thin `.dockerignore`
files. Fifteen language targets are supported, including SPA frameworks.

This repository is the source of truth. Documentation, the Python runtime, the
Bash compatibility renderer, the test suites and the portable Agent Skill are
all maintained here.

## Start here

Read in this order:

1. **New to containers?** [docs/GETTING-STARTED.md](docs/GETTING-STARTED.md) explains Docker, DevOps and DevSecOps from zero and includes a worked example for all 15 targets.
2. **[This file](README.md)** — what the project is, where everything lives and how to run it.
3. **[USER-GUIDE.md](USER-GUIDE.md)** — complete command reference, flag semantics and worked examples.
4. **[docs/CONFIGURATION.md](docs/CONFIGURATION.md)** — generated reference for every configuration option; **[docs/RESOLVED-EXAMPLE.json](docs/RESOLVED-EXAMPLE.json)** shows a fully resolved configuration.
5. **[CONTRIBUTING.md](CONTRIBUTING.md)** — development setup, change ownership and the checks a change must pass.
6. **[CHANGES.md](CHANGES.md)** and the [GitHub releases](https://github.com/rafaabou/docker-file-generator/releases) — release history and published artifacts.

## At a glance

Supported targets: Python · Go · Node.js · Rust · Java · Kotlin · Ruby · C# ·
PHP · Swift · Scala · Elixir · Clojure · Haskell · SPA (Vue, Vite,
React-style frontends).

```bash
cd ~/my-project
bash /path/to/docker-file-generator/create-dockerfile.sh --no-dockerfile-2 --fast
bash /path/to/docker-file-generator/create-dockerfile.sh --help
```

## Repository map

| Path | Responsibility | Owns |
| --- | --- | --- |
| `create-dockerfile.sh` | Stable public wrapper | Routing, input validation, flag and exit-code compatibility |
| `docker_file_generator/` | Python runtime | Detection, config resolution, registry, plugins, renderers, Click CLI |
| `bash-renderer/create-dockerfile-legacy.sh` | Bash compatibility renderer | Dockerfile.release, `--compose`, `--check`, `--all`, `--help` |
| `config/defaults.yaml` | Generated global defaults | Registry-derived defaults; regenerate, do not hand-edit |
| `docs/` | Reader documentation and generated reference | `GETTING-STARTED.md`, `ARCHITECTURE.md`, `CONFIGURATION.md`, `RELEASING.md`, `RESOLVED-EXAMPLE.json`, PDF build |
| `docs/languages/*-docker-guide/` | Per-language guides | Worked Dockerfiles, error catalog, `.dockerignore`, verification checklist (Markdown, LaTeX, PDF) |
| `tests/` | Python test suite | Unit, documentation, parity and generated-doc tests |
| `tests/bash/` | Bash test and release harness | 306-case suite, certification, golden corpus, skill vendor sync |
| `skills/dockerfile-generator/` | Portable Agent Skill package v1.2.0 | Installer, adapters, references, smoke suite, generated `vendor/` snapshot |
| `.forgejo/workflows/` | Self-hosted Forgejo CI | Python tests with coverage on push; Bash suite and 15-target certification on manual dispatch |
| `.github/workflows/` | GitHub workflows | Mirrored lint, test, coverage, skill, secret-scan and package checks; tag-triggered release publishing |

The root tree is authoritative. `skills/dockerfile-generator/vendor/` is a
generated snapshot of the root runtime and must never be edited directly.
For the reasoning behind the two renderers, see
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Ownership: tools and modes

| Mode | Owner | Notes |
| --- | --- | --- |
| `generate` (Dockerfile only) | Python plugins | All 15 targets have a registered plugin |
| Dockerfile.release, `--compose`, `--check`, `--all`, `--help` | Bash renderer | Invoked by the wrapper; output and exit codes are the compatibility contract |
| Configuration resolution | Python registry | Strict validation, provenance and `--explain` answers |
| Certification and corpus | `tests/bash/` | Real image builds and regression evidence |
| Installable skill | `skills/dockerfile-generator/` | Regenerated from the root runtime by `sync-skill-vendor.sh` |

If Python is missing or a plugin cannot serve a run (exit code `20`), the
wrapper falls back to the Bash renderer. A migration can therefore be rolled
back without changing any project configuration.

## Quick start

The wrapper routes to the right implementation automatically:

```bash
cd ~/my-project
bash /path/to/docker-file-generator/create-dockerfile.sh          # detect + generate + verify
bash /path/to/docker-file-generator/create-dockerfile.sh --help   # complete flag list
```

The Python CLI exposes the same generator directly:

```bash
cd /path/to/docker-file-generator
python3 -m docker_file_generator --help
python3 -m docker_file_generator generate ~/my-project --no-dockerfile-2 --fast
python3 -m docker_file_generator validate ~/my-project
python3 -m docker_file_generator route ~/my-project
python3 -m docker_file_generator reference
python3 -m docker_file_generator config show ~/my-project
python3 -m docker_file_generator config example .
python3 -m docker_file_generator explain defaults.port ~/my-project
python3 -m docker_file_generator init ~/my-project
```

`generate` writes Dockerfiles; `validate` checks a project and its config;
`route` reports which runtime would serve it; `reference` prints the option
table; `config show`, `config example` and `explain` inspect resolved values;
`init` writes a starter `dockerfile.yaml`.

## Agent Skill

A self-contained Agent Skill ships at
[`skills/dockerfile-generator/`](skills/dockerfile-generator/). It follows the
open Agent Skills format and supports Claude Code, OpenAI Codex, Cursor, GitHub
Copilot, Google Antigravity, Devin Desktop, OpenCode, Cline, Kiro and a generic
`AGENTS.md` fallback. It contains `SKILL.md`, an installer, references, a
352-case smoke suite and a generated `vendor/` snapshot of this runtime.

```bash
bash skills/dockerfile-generator/scripts/install.sh --list
bash skills/dockerfile-generator/scripts/install.sh --platform claude --scope project
bash skills/dockerfile-generator/scripts/generate.sh --project /path/to/app --no-dockerfile-2 --fast
```

Replace `claude` with `codex`, `cursor`, `copilot`, `antigravity`, `devin`,
`opencode`, `cline`, `kiro` or `generic`. Use `--platform all` for every unique
project layout, `--scope global` for a user-level install (GitHub Copilot is
project-only), `--dry-run` to preview and `--link` to symlink instead of copy.
See the [skill README](skills/dockerfile-generator/README.md) for the full
matrix. After changing the root runtime, run:

```bash
bash tests/bash/sync-skill-vendor.sh --sync
```

## Configuration

Configuration is layered YAML, highest precedence last:

1. `docker_file_generator/registry.py` built-in defaults
2. `config/defaults.yaml` (generated from the registry)
3. `dockerfile.conf` (legacy, only when no `dockerfile.yaml` exists)
4. `dockerfile.yaml` in the project
5. environment variables (`PORT`, `HEALTH`, `STOPSIGNAL`, `COMPOSE_BIND`, …)
6. CLI flags

Installed wheels do not need `config/defaults.yaml`: the registry values are
built in and identical. Validation is strict — unknown or duplicate keys,
wrong types and out-of-range values fail with file and line before anything is
written.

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

## Flags

| Flag | Effect |
| --- | --- |
| `--dry-run` | Show what it would do, write nothing |
| `--no-dockerfile-2` | Only Dockerfile |
| `--fast` | Skip docker/hadolint verification steps |
| `--multi-stage` | Builder/runtime Dockerfile for generic single-stage projects (language targets are already multi-stage) |
| `--init` | Write `dockerfile.conf` (PORT, HEALTH, …), edit and re-run |
| `--config FILE` | Load a specific configuration file instead of `dockerfile.yaml` |
| `--no-config` | Ignore every configuration file and use registry defaults |
| `--validate-config` | Validate configuration and stop before generating |
| `--print-config` | Print the resolved configuration as JSON and write nothing |
| `--explain KEY` | Explain one resolved option and stop |
| `--compose` | Also write `compose.yaml` |
| `--all` | Monorepo: one Dockerfile per detected app |
| `--check` | Verify Dockerfile matches detection (no writes) |
| `--force` | Back up an existing `Dockerfile`/`.dockerignore` to `*.pre-dfg`, then overwrite |
| `--legacy-names` | Also write the deprecated `Dockerfile-1`/`.dockerignore-1` aliases |

Every generated file starts with `# Generated by docker-file-generator`. The
tool recognises that marker and updates its own files in place. A file without
the marker is never overwritten silently: the run stops instead, unless
`--force` moves it aside first. `--dry-run` and `--check` write nothing.

Full semantics and examples are in [USER-GUIDE.md](USER-GUIDE.md). Generated
Compose files bind the app to `127.0.0.1` by default; set
`COMPOSE_BIND=0.0.0.0` only when remote host access is intentional.

## Multi-stage builds

All 15 language targets already produce a builder stage and a smaller runtime
stage. For a project with no detected language, add `--multi-stage` to get the
same shape: the builder starts from the full source context, then a minimal
runtime image copies `/app` from it and keeps only the tools needed to run.
Without the flag, the generic fallback remains a single-stage image.

```bash
bash /path/to/docker-file-generator/create-dockerfile.sh /path/to/project --no-dockerfile-2 --fast --multi-stage
python3 -m docker_file_generator generate /path/to/project --no-dockerfile-2 --multi-stage
```

The flag also works with Bash-owned modes such as `--compose` and `--all`.
Keep secrets out of the build context: the generated `.dockerignore` excludes
`.env` and common secret files, and `COPY --from=builder /app /app` copies
everything that remains in `/app`.

## Requirements

Generation and tests run offline. Image builds are offline only when base
images, package indexes and dependencies are cached or vendored.

| Tool | Why |
| --- | --- |
| `bash` 4+ | Wrapper and Bash renderer |
| GNU coreutils, `grep`, `sed`, `awk`, `find` | Detection and generation |
| `flock` | Parallel test harness |
| `python3` with `PyYAML`, `Jinja2`, `Click` | Python CLI and configuration manifest |
| `docker`, `docker compose` | Build/run checks and generated Compose images |
| `hadolint` | Dockerfile lint |
| `shellcheck` | Script lint |
| `git` | Repository metadata for OCI labels / GitHub detection |
| `curl` | Health and HTTP checks |

`docker`, `hadolint`, `shellcheck` and `git` are optional: generation still
works without them, with checks skipped or metadata left blank. PHP images use
PHP-FPM plus nginx under supervisor as a non-root user.

```bash
sudo apt update
sudo apt install -y bash docker.io docker-compose-plugin git curl util-linux shellcheck
sudo apt install -y python3-yaml python3-jinja2 python3-click
python3 -c "import yaml, jinja2, click; print('python deps ok')"
```

## Compatibility contract

All 15 Python plugins are checked byte for byte against the Bash renderer for
Dockerfile output and console text:

```bash
python3 -m pytest tests/test_cli_language_parity.py -q
```

With no YAML or `dockerfile.conf` present, Dockerfile generation is
byte-identical to the Bash renderer. The historical corpus comparison tool is
also available but needs a populated fixture directory; the golden manifest
contains checksums of regression outputs, not fixture sources.

```bash
python3 tests/parity_corpus.py --corpus /tmp/fixtures/all --console
bash ./tests/bash/golden-corpus.sh
```

`tests/bash/golden/manifest.tsv` is generated evidence: do not
hand-edit it.

## Verification

```bash
bash ./tests/bash/run-all.sh                  # 306 cases
python3 -m pytest tests -q                              # 544 Python unit + parity tests
python3 -m pytest tests -q --cov=docker_file_generator --cov-fail-under=99  # 99% gate
bash skills/dockerfile-generator/scripts/verify.sh      # Skill syntax + 352-case smoke suite
bash tests/bash/sync-skill-vendor.sh --check  # Vendor parity
FULL=1 bash ./tests/bash/run-all.sh           # + docker/hadolint checks
E2E=1  bash ./tests/bash/run-all.sh           # + build and run 5 images
```

On failure the temporary workspace path is printed and kept for debugging; on
success it is cleaned and `ALL TESTS OK` is printed. Set
`KEEP_FIXTURES=/tmp/fixtures` to keep a successful workspace. The CI workflows
run lint, unit tests, coverage, skill verification, vendor parity, secret
scanning and package smoke tests. The full 306-case suite runs weekly and on
manual dispatch, and the Docker certification workflow is manual.

## Certification

```bash
bash ./tests/bash/certify-all.sh
CERTIFY_TARGETS=python,ruby bash ./tests/bash/certify-all.sh
CERTIFY_CONFIG=tests/bash/configs/non-default.yaml \
    bash ./tests/bash/certify-all.sh
```

The runner builds real Dockerfile images, runs HTTP or CLI fixtures, checks
health and root behavior, and prints a PASS/FAIL matrix for all 15 targets.
`CERTIFY_KEEP_WORK=1` retains logs, `CERTIFY_BUILD_TIMEOUT` changes the
per-image build limit and `CERTIFY_OFFLINE=1` requires Docker's network to be
disabled. Online certification is 15/15; offline builds need cached or
vendored dependencies.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for setup, generated files that must be
regenerated, and the checks expected before a pull request. Report
vulnerabilities privately as described in [SECURITY.md](SECURITY.md).

## Releases

Release notes live in [CHANGES.md](CHANGES.md); published versions and
artifacts are on the [GitHub releases page](https://github.com/rafaabou/docker-file-generator/releases).
Publishing is GitHub-only — no PyPI account or token is required. The release
workflow checks the Python tests, generated snapshots, tag/version match and
distribution metadata before attaching the sdist and wheel. The package version
is derived from `docker_file_generator.__version__`. The full procedure is in
[docs/RELEASING.md](docs/RELEASING.md).

## License

MIT. See [LICENSE](LICENSE).
