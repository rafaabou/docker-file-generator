# Upstream runtime notes

This skill wraps **Docker File Generator**, a Bash/Python Dockerfile generator.
The skill itself is thin: it validates dependencies, resolves the project path,
and forwards flags to a generated runtime snapshot in `vendor/`.

## Snapshot provenance

| Field | Value |
| --- | --- |
| Source | `https://github.com/rafaabou/docker-file-generator` |
| Snapshot date | 2026-10-24 |
| Runtime version | 0.1.0 |
| License | MIT |

See `vendor/UPSTREAM.txt` for the precise file list, exclusions, and content
hash. The snapshot is included for self-contained use and is MIT licensed as
part of this package. See `../NOTICE`.

The snapshot has no local patches. Runtime behavior, including the generated
`docker run` cheat-sheet, is fixed upstream and then re-vendored.

## Why vendor a snapshot?

The skill must work when the agent cannot reach GitHub and when the user has not
cloned the generator. Vendoring also pins behavior so the skill's smoke tests are
reproducible.

The tradeoff is size and freshness: the snapshot includes the full Python
package and the 6,000-line legacy Bash renderer. Refresh it deliberately, not on
every run.

## Runtime architecture

- `vendor/create-dockerfile.sh` is the compatibility wrapper.
- For Dockerfile-1-only runs (`--no-dockerfile-2`, without `--compose`,
  `--check`, or `--all`), the wrapper asks the Python router which plugin should
  handle the project.
- All 15 targets have Python plugins for Dockerfile-1.
- Dockerfile-2, `--compose`, `--check`, `--all`, and `--help` are owned by
  `vendor/bash-renderer/create-dockerfile-legacy.sh`.
- If Python is missing, the plugin cannot claim the project, or a plugin fails,
  the wrapper falls back to the Bash renderer. Generation should still succeed.
- `vendor/config/defaults.yaml` is a generated copy of the Python registry
  defaults. The Python package also has the defaults built in; the file is kept
  for parity and documentational value.

## Refresh procedure

Run this from the upstream repository root:

1. Make and test the runtime change:
   ```bash
   bash ./tests/bash/run-all.sh
   python3 -m pytest tests -q --cov=docker_file_generator --cov-fail-under=99
   ```
2. Regenerate the snapshot:
   ```bash
   bash tests/bash/sync-skill-vendor.sh --sync
   ```
3. Verify the regenerated snapshot:
   ```bash
   bash tests/bash/sync-skill-vendor.sh --check
   make -C skills/dockerfile-generator verify
   ```
4. Commit the runtime change and the regenerated `vendor/` together.

Do not edit vendored files casually. Keep skill-specific changes in `scripts/`,
`adapters/`, `references/`, or `tests/`.

## Compatibility contract

The Bash renderer is the compatibility baseline. The Python plugins are
verified against it for Dockerfile-1 output and console text in the upstream
repository's parity tests. A migrated language can be rolled back at any time:
the wrapper sends Bash-owned modes to the legacy renderer without requiring a
project configuration change.

The skill is covered by the upstream CI: vendor parity and the smoke suite run
on every push and pull request.

## Upstream docs

The upstream repository contains a full `README.md`, `USER-GUIDE.md`, and
`docs/CONFIGURATION.md`. They are not vendored here to keep the skill focused.
The upstream help text is available through:

```bash
bash scripts/generate.sh --upstream-help
```
