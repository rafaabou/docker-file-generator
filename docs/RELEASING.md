# Releasing

Releases are published on GitHub only. No PyPI account, token or trusted
publishing setup is needed. The release workflow attaches the sdist and wheel
to a GitHub release.

## Prepare

1. Bump `docker_file_generator.__version__` and add the user-visible change to
   `CHANGES.md`.
2. Regenerate derived files, in this order: `config/defaults.yaml` first, then
   `docs/CONFIGURATION.md`, `docs/RESOLVED-EXAMPLE.json`, the skill vendor
   snapshot, and `USER-GUIDE.pdf` (see `CONTRIBUTING.md`).
3. Run the checks locally:

   ```bash
   uv sync --locked --extra dev
   uv run --no-sync python -m pytest tests -q
   uv run --no-sync python -m pytest tests -q --cov=docker_file_generator --cov-fail-under=99
   uv run --no-sync bash tests/bash/sync-skill-vendor.sh --check
   uv run --no-sync bash skills/dockerfile-generator/scripts/verify.sh
   bash tests/bash/check-golden.sh
   uv run --no-sync python -m build && uv run --with twine twine check dist/*
   ```

4. Commit the changes in a git clone of the repository. A plain source
   checkout without `.git` cannot be published from.

## Publish

Push a tag whose name matches the package version, for example:

```bash
git tag v0.1.0
git push origin v0.1.0
```

The `Release` workflow then:

- installs from the committed `uv.lock` with `--locked`;
- runs the Python suite, vendor parity and skill verification;
- checks that the tag matches `docker_file_generator.__version__`;
- builds the distributions and validates metadata with `twine check`;
- publishes the release with generated release notes.

The workflow has read-only permissions by default; `contents: write` is
granted only to the publishing job. If any earlier step fails, no release is
created.
