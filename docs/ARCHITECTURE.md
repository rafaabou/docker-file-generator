# Architecture in one page

This project generates Dockerfiles for 15 language targets while keeping the
original shell interface working. There are two renderers because they solve
two different problems:

- **Python plugins** own Dockerfile: they detect the project, resolve
  configuration with provenance, and render a multi-stage build from source.
- **Bash compatibility renderer** (`bash-renderer/create-dockerfile-legacy.sh`)
  owns Dockerfile.release, `--compose`, `--check`, `--all` and `--help`. It preserves
  the original output and exit codes that existing users rely on.

`create-dockerfile.sh` is the stable public wrapper. It validates input, calls
`docker_file_generator.routing.route()`, and either runs a Python plugin or
hands off to the Bash renderer. `python3 -m docker_file_generator` is the stable
Python entrypoint and follows the same routing decision. The result is one
tool with two implementations, not two competing projects.

## Python runtime

| Layer | Responsibility |
| --- | --- |
| `registry.py` | The single source of truth for options, defaults and their documentation |
| `config.py` | Strict resolution of environment, project config, CLI and defaults, with a source for every value |
| `detection/` and `plugins/languages.py` | Find the language and turn observed facts into a plugin request |
| `render/` | Render Dockerfile and `.dockerignore`, then apply shared post-processing (secrets, health, OCI labels, cheatsheet) |
| `docs.py` | Generate the configuration reference and resolved example from the registry |

Generated files (`config/defaults.yaml`, `docs/CONFIGURATION.md`,
`docs/RESOLVED-EXAMPLE.json`, `skills/dockerfile-generator/vendor/` and
`USER-GUIDE.pdf`) are outputs, not sources. Regenerate them with the commands
in [CONTRIBUTING.md](../CONTRIBUTING.md).

## Verification map

| Check | What it protects |
| --- | --- |
| `pytest tests` | 544 tests: detection, rendering, configuration, docs, CLI parity; 99% coverage gate |
| `tests/bash/run-all.sh` | The 306-case Bash compatibility suite |
| `tests/bash/check-golden.sh` | Generated output against the stable golden manifest |
| `skills/dockerfile-generator/scripts/verify.sh` | The portable Skill package and its vendor snapshot |
| `tests/check_image_tags.py` | Default container image tags still exist upstream |
| `docs/check-guide-pdf.sh` | The PDF still matches the Markdown guide |

CI runs the fast gates on every pull request and the slow image-tag, full Bash
and PDF checks on a schedule. See [RELEASING.md](RELEASING.md) for the release
gates.
