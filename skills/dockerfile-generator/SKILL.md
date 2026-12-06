---
name: dockerfile-generator
description: Generate production-ready Dockerfiles, .dockerignore files, and optional compose.yaml for 15 targets (14 languages plus SPA frameworks). Use when containerizing an app, refreshing a Dockerfile, or adding a monorepo build.
license: MIT
compatibility: Requires bash 4.4+, python3 3.10+, and the Python packages click, PyYAML, and Jinja2. Docker, hadolint, and shellcheck are optional.
metadata:
  version: "1.2.0"
  author: "Mohamed Rafaa TOUNEKTI"
  upstream: "https://github.com/rafaabou/docker-file-generator"
  upstream-version: "0.1.0"
---

# Dockerfile Generator

Generate Dockerfiles from the project itself, not from a blank template. The
bundled runtime detects the language, framework, package manager, port, and
health endpoint, then writes a `Dockerfile` (multi-stage for most targets) and,
where supported, a release-asset `Dockerfile.release`, plus the matching
`.dockerignore` files.

## When to use

Use this skill when the user asks to:

- containerize an application or add a Dockerfile
- create or refresh a production multi-stage build
- generate `compose.yaml` for an app and its backing services
- add Dockerfiles to a monorepo
- check whether an existing `Dockerfile` still matches the project
- work with Python, Go, Node.js/SPA, Rust, Java, Kotlin, Ruby, C#, PHP,
  Swift, Scala, Elixir, Clojure, or Haskell

Run the generator before hand-writing a Dockerfile. Inspect its output first,
then make deliberate project-specific edits only when the detected result needs
them.

## Quick start

Let `SKILL_DIR` be the directory containing this `SKILL.md`:

```bash
SKILL_DIR=/path/to/dockerfile-generator

# Preview, write nothing
bash "$SKILL_DIR/scripts/generate.sh" --project /path/to/app --dry-run

# Generate Dockerfile only, skipping Docker/hadolint verification
bash "$SKILL_DIR/scripts/generate.sh" --project /path/to/app \
  --no-dockerfile-2 --fast

# Full default run (may also write Dockerfile.release)
bash "$SKILL_DIR/scripts/generate.sh" --project /path/to/app
```

- `--no-dockerfile-2` writes only Dockerfile and its `.dockerignore`.
- `--fast` skips Docker build and hadolint checks. Use it when Docker is
  unavailable or the user only wants files.
- Without `--fast`, the generator may run Docker/hadolint verification. That is
  slower and requires those tools.
- Without `--no-dockerfile-2`, the generator may also write Dockerfile.release and
  `Dockerfile.release.dockerignore`.

The wrapper prints the resolved project path and the runtime it is using, then
propagates the generator's exit code. A nonzero exit means generation or
verification failed; read stderr before retrying.

## Common commands

| Goal | Command (after `--project /path/to/app`) |
| --- | --- |
| Preview without writing | `--dry-run` |
| Dockerfile only | `--no-dockerfile-2 --fast` |
| Full generated output | no extra flags |
| Also write `compose.yaml` | `--compose` |
| Monorepo, one app at a time | `--all` |
| Verify Dockerfile matches detection | `--check` |
| Refuse to overwrite existing output | `--no-clobber` |
| Skip the automatic backup copy | `--no-backup` |
| Create a starter `dockerfile.conf` | `--init` |
| Use a specific config file | `--config dockerfile.yaml` |
| Ignore all config files | `--no-config` |
| Validate configuration only | `--validate-config` |
| Print resolved config as JSON | `--print-config` |
| Explain one setting | `--explain defaults.port` |
| Show the upstream full help | `--upstream-help` |

`--all` cannot be combined with `--compose`; run `--compose` separately in each
application directory. `--dry-run` and `--check` cannot be combined. Pass at most
one positional project directory; use `--project` for clarity.

### Backups and overwrite safety

Before overwriting generated files, the wrapper copies the existing
`Dockerfile`, `Dockerfile.release`, `.dockerignore*`, and `compose.yaml` to a
per-project state directory:

```text
${XDG_STATE_HOME:-$HOME/.local/state}/dockerfile-generator/backups/<project-key>/<timestamp>-<pid>/
```

The backup lives outside the build context on purpose, so it is never sent to
the Docker daemon. If a run goes wrong, copy the files back from the printed
`backup:` path. Use `--no-backup` to skip the copy, or `--no-clobber` to fail
instead when an output file already exists.

## Configuration

The generator reads, in increasing precedence:

1. built-in registry defaults
2. the bundled `vendor/config/defaults.yaml`
3. `dockerfile.conf` (legacy, only when no `dockerfile.yaml` exists)
4. `dockerfile.yaml` in the project
5. environment variables
6. CLI flags

Common environment overrides:

```bash
PORT=8080 HEALTH=/ready STOPSIGNAL=SIGTERM COMPOSE_BIND=127.0.0.1 \
  bash "$SKILL_DIR/scripts/generate.sh" --project /path/to/app --fast
```

Other supported variables include `EXTRA_COPY`, `EXTRA_RUN`,
`EXTRA_DIRECTIVES`, `D2_ASSET_URL`, and `D2_ASSET_SHA_URL`. See
`references/FLAGS.md` for details.

## Output and verification

A successful run normally writes:

- `Dockerfile` - builds from the project source
- `Dockerfile.release` - installs from a release/package registry, when supported
- `.dockerignore` or `.dockerignore` / `Dockerfile.release.dockerignore`
- `compose.yaml` only when `--compose` is used

In monorepo mode (`--all`), output is prefixed per application, for example
`frontend.Dockerfile` and `frontend.dockerignore`. Build it with:

```bash
docker build -f frontend.Dockerfile -t frontend:1 .
```

After generation:

1. Inspect the files and confirm the base image, build stages, exposed port,
   health check, and runtime user are appropriate.
2. Check the printed `backup:` path when an existing file was replaced.
3. Run `hadolint Dockerfile` if hadolint is available.
4. Run the project's build or tests when the environment allows it.
5. Use `--check` to confirm Dockerfile still matches current detection.

`--check` has deliberate limits:

- It compares selected instruction groups (`FROM`, `EXPOSE`, `HEALTHCHECK`,
  `ENTRYPOINT`, `CMD`, `USER`, `STOPSIGNAL`, `LABEL`, `VOLUME`, `ARG`, `ENV`,
  and `RUN`), OCI `LABEL` continuation lines, `.dockerignore`, and any
  existing `Dockerfile.release` / `Dockerfile.release.dockerignore`. It ignores `COPY`, `WORKDIR`, and
  comments.
- Exit `0` means no drift, exit `1` means real drift, and exit `2` means there
  is no `Dockerfile` baseline yet. Run once without `--check` first.
- It is a detection consistency check, not a linter or a full content diff. Use
  `git diff`, hadolint, and the project's tests for a full review.

## Safety rules for the agent

- Run `git status` and `--dry-run` before generating in a repository that may
  already contain `Dockerfile`, `Dockerfile.release`, `.dockerignore*`, or
  `compose.yaml`. The generator can overwrite generated paths, although the
  wrapper backs them up by default.
- Do not silently overwrite a user's hand-written Dockerfile. If one exists,
  show the diff or ask before replacing it. Prefer `--no-clobber` when the
  existing files must be preserved exactly.
- Keep the printed backup path until the generated output has been reviewed.
- Do not modify `vendor/`. It is a generated runtime snapshot covered by this
  package's MIT license; update it only through a deliberate snapshot refresh.
- Do not add secrets, private registry credentials, or host-specific paths to
  generated files.
- Use `--fast` when Docker is unavailable, but tell the user that build and
  lint verification were skipped.
- Generated Compose files bind to `127.0.0.1` by default. Set
  `COMPOSE_BIND=0.0.0.0` only when remote access is intentional.

## Supported agents

The same `SKILL.md` works with the Agent Skills layout used by Claude Code,
OpenAI Codex, Cursor, GitHub Copilot, Google Antigravity, Devin Desktop,
OpenCode, Cline, and Kiro. Use `scripts/install.sh` to place the skill in the
right directory, or copy the whole folder manually. See `README.md` for the
full path matrix.

For tools that do not load `SKILL.md`, use `adapters/AGENTS.md` (generic),
`adapters/copilot-instructions.md` (older Copilot), `adapters/cline-rule.md`
(older Cline), or `adapters/kiro-steering.md` (older Kiro).

## Troubleshooting

- **`python3` missing or too old** - install Python 3.10 or newer; run
  `--check-deps` to see the detected version.
- **Missing Python packages** - run
  `python3 -m pip install -r "$SKILL_DIR/requirements.txt"`.
- **Docker/hadolint unavailable** - use `--fast`; verification is skipped.
- **Wrong language detected** - add the expected marker file (for example
  `go.mod` or `requirements.txt`) or use a `dockerfile.yaml` override; run
  `--dry-run` to inspect detection before writing.
- **Dockerfile.release missing** - not every language/target supports it; run
  `--no-dockerfile-2` if Dockerfile is all that is needed.
- **Path with spaces** - quote the path; the wrapper handles spaces.
- **`--check` exits 2** - there is no `Dockerfile` baseline yet. Generate
  once without `--check`, then rerun the check.
- **`--check` reports drift** - the existing Dockerfile no longer matches
  detection. Review the diff and regenerate, or keep the hand-written file and
  document why.
- **Need the previous generated files** - restore them from the `backup:` path
  printed during the run.
- **macOS uses bash 3.2** - install a newer bash (`brew install bash`) and run
  the scripts with it; the wrapper requires bash 4.4+.
- **Installer refuses a destination** - it will not write to `/`, system
  directories, your home directory itself, the skill source, or a directory
  that would nest the source inside the destination. Choose a normal skills
  path or `--target`.

More detail: `references/FLAGS.md`, `references/LANGUAGES.md`,
`references/TROUBLESHOOTING.md`, and `references/UPSTREAM.md`.
