# Contributing

This repository is the source of truth for the generator, its documentation and
the portable Agent Skill. The [README](README.md) is the orientation document;
[USER-GUIDE.md](USER-GUIDE.md) is the command reference;
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) explains the two renderers and
[docs/RELEASING.md](docs/RELEASING.md) is the publish checklist.

## Development setup

```bash
uv sync --extra dev          # or: python -m pip install -e ".[dev]"
uv run pre-commit install
```

Python 3.10+ is required. `uv.lock` pins the development resolution. Docker,
`hadolint`, `shellcheck` and `git` are optional for generation but needed for
the full verification and certification runs.

## Where changes belong

| Change | Edit | Do not edit |
| --- | --- | --- |
| Generation behavior for a language | `docker_file_generator/plugins/`, `detection/`, `render/` | `skills/dockerfile-generator/vendor/` |
| New or changed configuration option | `docker_file_generator/registry.py`, `config.py` | `docs/CONFIGURATION.md`, `config/defaults.yaml` by hand |
| CLI flags and routing | `docker_file_generator/cli.py`, `routing.py`, `create-dockerfile.sh` | Generated option tables |
| Dockerfile.release, Compose, `--all`, `--check` | `bash-renderer/create-dockerfile-legacy.sh` | The wrapper's compatibility behavior |
| User documentation | `README.md`, `USER-GUIDE.md`, `docs/GETTING-STARTED.md`, `docs/languages/*-docker-guide/` | `USER-GUIDE.pdf` by hand |
| Skill packaging | `skills/dockerfile-generator/` (not `vendor/`) | Generated vendor snapshot |
| CI workflows | `.forgejo/workflows/`, `.github/workflows/` | Generated docs, configuration or vendor snapshots |

Generated files come from the root tree and must be regenerated, not patched:

```bash
# Order matters: the resolved example reads config/defaults.yaml.
python3 -c 'from pathlib import Path; from docker_file_generator.registry import render_defaults_yaml; Path("config/defaults.yaml").write_text(render_defaults_yaml())'
python3 -m docker_file_generator reference --output docs/CONFIGURATION.md
python3 -m docker_file_generator config example . > docs/RESOLVED-EXAMPLE.json
bash tests/bash/sync-skill-vendor.sh --sync
bash ./tests/bash/golden-corpus.sh
bash docs/build-guide-pdf.sh        # needs pandoc and a Chromium/Chrome binary
```

`tests/bash/golden/manifest.tsv` is generated evidence, never
configuration. Its `.env` checksums are random by design (fresh credentials),
so compare generated Dockerfile digests rather than whole manifests. The skill's
`vendor/` snapshot is generated from the root runtime; `sync-skill-vendor.sh --check`
enforces that relationship in CI.

## Checks before a pull request

Run the suite that covers the files you touched, then the broader checks:

```bash
python3 -m pytest tests -q                              # unit, docs, parity
python3 -m pytest tests -q --cov=docker_file_generator --cov-fail-under=99  # 99% gate
bash ./tests/bash/run-all.sh                  # 306-case Bash suite
bash skills/dockerfile-generator/scripts/verify.sh      # skill syntax + smoke suite
bash tests/bash/sync-skill-vendor.sh --check  # vendor parity
uv run ruff check .
```

For Docker behavior use `FULL=1` (`docker`/`hadolint` checks) or `E2E=1`
(build and run images) on `run-all.sh`, and
`bash ./tests/bash/certify-all.sh` for the 15-target matrix. Include
the exact commands and results in the pull request description. On failure the
harness prints the retained temporary workspace path.

## Adding a language target

1. Register the target and its options in `docker_file_generator/registry.py`.
2. Add detection and a plugin under `docker_file_generator/`; keep Dockerfile
   output byte-identical to the Bash renderer.
3. Add unit and parity coverage under `tests/`, plus a fixture in
   `tests/bash/`.
4. Regenerate configuration docs and the skill vendor snapshot.
5. Run the checks above and `certify-all.sh` for the new target.
6. Record the user-visible change in `CHANGES.md`.

## Pull requests

Keep changes focused, preserve the wrapper's output and exit-code contract, and
do not change generated files by hand. Document user-visible changes in
`CHANGES.md`; releases are published from the
[GitHub releases page](https://github.com/rafaabou/docker-file-generator/releases).
Report security issues privately as described in [SECURITY.md](SECURITY.md).
