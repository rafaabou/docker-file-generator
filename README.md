# Docker File Generator

Language Support - Complete command reference for 15 supported languages and targets

**At a glance — 15 supported languages and targets:** Python · Go · Node.js · Rust · Java · Kotlin · Ruby · C# · PHP · Swift · Scala · Elixir · Clojure · Haskell · SPA frameworks

**Mohamed Rafaa TOUNEKTI** — DevOps & DevSecOps Engineer  
LinkedIn: <https://linkedin.com/in/mohamed-rafaa-tounekti>  
Email: <rafaabou@gmail.com>  
GitHub: <https://github.com/rafaabou>  
2026

One command, production-grade Dockerfiles for any project. Detects the
language from marker files (go.mod, requirements.txt, Gemfile, pom.xml...),
then writes `Dockerfile-1` (build from your source) and, where the language
supports it, `Dockerfile-2` (install from a package registry), plus thin
`.dockerignore` files.

## Supported languages and targets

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

## Repository layout

```text
create-dockerfile.sh           compatibility entrypoint
docker_file_generator/         Python runtime, plugins, renderers, configuration
legacy/                        Bash renderer for Dockerfile-2, compose, check, --all
config/defaults.yaml           generated defaults copied from the registry
all/dockerfile-tests/          306-case Bash suite, certification, golden corpus
all/*-docker-guide/            per-language Docker guides (Markdown, LaTeX, PDF)
tests/                         Python unit, parity, and documentation tests
skills/dockerfile-generator/   portable Agent Skill (v1.2.0, 352 smoke tests)
docs/                          configuration reference and PDF build
```

The root tree is the only source of truth. The skill's `vendor/` directory is
generated from this runtime; see [Agent Skill](#agent-skill).

## Usage

The entrypoint is unchanged:

    cd ~/my-project
    bash /path/to/docker-file-generator/create-dockerfile.sh          # detect + generate + verify
    bash /path/to/docker-file-generator/create-dockerfile.sh --help   # all flags

`create-dockerfile.sh` is a thin compatibility wrapper. Dockerfile-1-only
runs (`--no-dockerfile-2`, without `--compose`, `--check`, or `--all`) go to
the matching Python plugin for all 15 targets. Dockerfile-2 release assets,
`--compose`, `--check` drift detection and monorepo mode go straight to the
Bash renderer, which still owns those modes. The Bash renderer itself is kept,
unchanged, in
[`legacy/create-dockerfile-legacy.sh`](legacy/create-dockerfile-legacy.sh).

### Python CLI

The same generator is available directly through Click:

    cd /path/to/docker-file-generator
    python3 -m docker_file_generator --help
    python3 -m docker_file_generator generate ~/my-project --no-dockerfile-2 --fast
    python3 -m docker_file_generator validate ~/my-project
    python3 -m docker_file_generator route ~/my-project      # python or legacy
    python3 -m docker_file_generator reference                # generated option table
    python3 -m docker_file_generator config show ~/my-project # resolved values + provenance
    python3 -m docker_file_generator config example .         # resolved-JSON example
    python3 -m docker_file_generator explain defaults.port ~/my-project
    python3 -m docker_file_generator init ~/my-project        # starter dockerfile.yaml

## Agent Skill

The repository root ships a portable Agent Skill at
[`skills/dockerfile-generator/`](https://github.com/rafaabou/docker-file-generator/tree/main/skills/dockerfile-generator).
It follows the open Agent Skills format and works with Claude Code, OpenAI
Codex, Cursor, GitHub Copilot, Google Antigravity, Devin Desktop, OpenCode,
Cline, Kiro, and a generic `AGENTS.md` fallback.

The skill is self-contained: `SKILL.md`, installer, references, a 352-case
smoke suite, and a generated `vendor/` snapshot of this generator. It is
maintained in this repository only; edit the root runtime and regenerate the
snapshot with `all/dockerfile-tests/sync-skill-vendor.sh`.

Install it into a project:

```bash
bash skills/dockerfile-generator/scripts/install.sh --list
bash skills/dockerfile-generator/scripts/install.sh --platform claude --scope project
```

Replace `claude` with `codex`, `cursor`, `copilot`, `antigravity`, `devin`,
`opencode`, `cline`, `kiro`, or `generic`. Use `--platform all --scope project`
to install every unique project layout, `--scope global` for a user-level
install (GitHub Copilot is project-only), and `--dry-run` to preview. The
installer copies the complete package, including the vendored runtime; `--link`
symlinks it instead.

Run the skill directly:

```bash
bash skills/dockerfile-generator/scripts/generate.sh --project /path/to/app \
  --no-dockerfile-2 --fast
```

See
[`skills/dockerfile-generator/README.md`](https://github.com/rafaabou/docker-file-generator/blob/main/skills/dockerfile-generator/README.md)
for the full agent matrix, manual install, fallback adapters, and package layout.

## Configuration

Configuration is layered YAML, highest precedence last:

1. `docker_file_generator/registry.py` built-in defaults
2. `config/defaults.yaml` (generated from the registry)
3. `dockerfile.conf` (legacy, only when no `dockerfile.yaml` exists)
4. `dockerfile.yaml` in the project
5. environment variables (`PORT`, `HEALTH`, `STOPSIGNAL`, `COMPOSE_BIND`, ...)
6. CLI flags

The checked-in `config/defaults.yaml` is generated from the registry
defaults. Installed wheels do not need it: the registry values are built in
and identical, and the Python CLI works without the file.

Validation is strict: unknown keys, duplicate keys, wrong types and
out-of-range values fail with the file and line, before any file is written.

    defaults:
      port: 9100
      health: /ready
    images:
      python: python:3.12.4-alpine
    backing_services:
      postgres:
        image: postgres:16-alpine

Every option is documented in
[`docs/CONFIGURATION.md`](docs/CONFIGURATION.md) (generated from the registry)
with a worked example in [`docs/RESOLVED-EXAMPLE.json`](docs/RESOLVED-EXAMPLE.json).

## Flags

| Flag | Effect |
|---|---|
| `--dry-run` | show what it would do, write nothing |
| `--no-dockerfile-2` | only Dockerfile-1 |
| `--fast` | skip docker/hadolint verification steps |
| `--init` | write `dockerfile.conf` (PORT, HEALTH, ...), edit and re-run |
| `--config FILE` | load a specific configuration file instead of `dockerfile.yaml` |
| `--no-config` | ignore every configuration file and use registry defaults |
| `--validate-config` | validate configuration and stop before generating |
| `--print-config` | print the resolved configuration as JSON and write nothing |
| `--explain KEY` | explain one resolved option and stop |
| `--compose` | also write `compose.yaml` |
| `--all` | monorepo: one Dockerfile per detected app |
| `--check` | verify Dockerfile-1 matches detection (no writes) |

## Requirements

Generation and the test suite run offline. Image builds are offline only when
base images, package indexes, and dependencies are already cached or vendored.

### Tools

| Tool | Why |
| --- | --- |
| `bash` 4+ | Wrapper + legacy renderer |
| GNU coreutils, `grep`, `sed`, `awk`, `find` | Detection and generation |
| `flock` | Parallel test harness |
| `docker`, `docker compose` | Build/run checks, generated Compose images |
| `hadolint` | Dockerfile lint |
| `shellcheck` | Script lint |
| `git` | Repo metadata for OCI labels / GitHub detection |
| `curl` | Health and HTTP checks |
| `python3` + `PyYAML`, `Jinja2`, `Click` | Python CLI and config manifest |

Debian/Ubuntu:

```bash
sudo apt update
sudo apt install -y bash docker.io docker-compose-plugin git curl util-linux shellcheck
sudo apt install -y python3-yaml python3-jinja2 python3-click

# hadolint if not in apt:
sudo wget -O /usr/local/bin/hadolint \
  https://github.com/hadolint/hadolint/releases/download/v2.15.1/hadolint-Linux-x86_64
sudo chmod +x /usr/local/bin/hadolint
```

Quick check:

```bash
bash --version && docker --version && hadolint --version && shellcheck --version && flock --version
python3 -c "import yaml, jinja2, click; print('python deps ok')"
```

`docker`, `hadolint`, `shellcheck`, and `git` are optional: the generator still
works without them; the matching checks are skipped or the metadata is blank.

Generated Compose files bind the app to `127.0.0.1` by default. Set
`COMPOSE_BIND=0.0.0.0` only when remote host access is intentional. PHP images
use PHP-FPM plus nginx under supervisor as a non-root user.

Full command reference: [`USER-GUIDE.md`](USER-GUIDE.md).

## Migration compatibility contract

The Bash renderer in `legacy/` is the compatibility baseline. All 15 Python
plugins are verified against it byte for byte for Dockerfile-1 files and
console output by `tests/test_cli_language_parity.py`:

    python3 -m pytest tests/test_cli_language_parity.py -q

With no YAML or `dockerfile.conf` present, Dockerfile-1 generation is
byte-identical to the Bash renderer. A migrated language can be rolled back at
any time: the wrapper sends Bash-owned modes straight to the Bash renderer, so
no project configuration has to change.

The historical whole-corpus comparison tool is still available:

    python3 tests/parity_corpus.py --corpus /tmp/fixtures/all --console

It expects a directory of fixture projects. `golden-corpus.sh` writes a
checksum manifest of the regression outputs, not the fixture sources, so the
`/tmp/fixtures/all` corpus has to be populated separately.

Regenerate the baseline corpus with:

    bash ./all/dockerfile-tests/golden-corpus.sh

The resulting manifest is:

    ./all/dockerfile-tests/golden/manifest.tsv

Do not hand-edit that manifest; it is generated evidence, not configuration.

## Tests

    bash ./all/dockerfile-tests/run-all.sh                # 306 cases
    python3 -m pytest tests -q                            # Python unit + parity tests
    bash skills/dockerfile-generator/scripts/verify.sh    # Agent Skill syntax + 352-case smoke suite
    bash all/dockerfile-tests/sync-skill-vendor.sh --check # skill vendor parity
    FULL=1 bash ./all/dockerfile-tests/run-all.sh         # + docker/hadolint checks
    E2E=1  bash ./all/dockerfile-tests/run-all.sh         # + really build+run 5 images

On failure the temp workspace path is printed and kept for debugging;
on success it is cleaned automatically and `ALL TESTS OK` is printed. Set
`KEEP_FIXTURES=/tmp/fixtures` to copy the successful workspace before cleanup.

CI runs lint, unit tests, coverage, skill verification, skill vendor parity,
secret scanning, and package smoke tests on every push and pull request. The
full 306-case suite runs on a weekly schedule and on manual dispatch.

For local development:

    python -m pip install -e ".[dev]"    # or: uv sync --extra dev
    pre-commit install

`uv.lock` pins the development resolution.

## 15-target certification

    bash ./all/dockerfile-tests/certify-all.sh
    CERTIFY_TARGETS=python,ruby bash ./all/dockerfile-tests/certify-all.sh
    CERTIFY_CONFIG=all/dockerfile-tests/configs/non-default.yaml \
        bash ./all/dockerfile-tests/certify-all.sh   # non-default config

The certification runner builds real Dockerfile-1 images, runs HTTP or CLI
fixtures, checks health/root behavior, and prints a PASS/FAIL matrix for all
15 targets. Set `CERTIFY_KEEP_WORK=1` to retain logs, `CERTIFY_BUILD_TIMEOUT`
to change the per-image build limit, and `CERTIFY_OFFLINE=1` to require
Docker's network to be disabled. Online certification is currently 15/15;
offline image builds require dependencies and package indexes to be cached or
vendored.

History: see CHANGES.md. The root tree is the only source of truth.

- `skills/dockerfile-generator/` is the only Agent Skill package. Its `vendor/`
  directory is a generated snapshot of the root runtime; do not edit it by
  hand. Update the root files, then run
  `bash all/dockerfile-tests/sync-skill-vendor.sh --sync`.
- The former standalone `dockerfile-generator-skill` repository is archived.
  The committed `dockerfile-generator/` harness mirror and the generated
  service mirrors under `src/` are no longer part of this checkout.

## License

MIT. See [LICENSE](LICENSE).
