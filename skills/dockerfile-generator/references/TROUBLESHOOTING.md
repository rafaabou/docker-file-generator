# Troubleshooting

## `python3: command not found` or Python is too old

Install Python 3.10 or newer. On Debian/Ubuntu:

```bash
sudo apt update
sudo apt install -y python3 python3-pip
```

Check:

```bash
python3 --version
bash scripts/generate.sh --check-deps
```

The wrapper rejects Python older than 3.10 with a `[MISSING] python3 3.10+
required` message.

## `[MISSING] Python package: ...`

The message names the distribution, the detected version, and the supported
range, for example:

```text
[MISSING] Python package: PyYAML 5.4 (need >=6.0,<7)
```

Install the pinned dependencies:

```bash
python3 -m pip install -r requirements.txt
```

On distributions that mark the system Python as externally managed (PEP 668),
use a virtual environment:

```bash
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements.txt
```

On Debian/Ubuntu, distro packages are also available:

```bash
sudo apt install python3-yaml python3-jinja2 python3-click
```

Verify:

```bash
bash scripts/generate.sh --check-deps
```

## `[MISSING] vendored runtime`

The skill was copied without its `vendor/` directory. Reinstall or copy the
whole skill folder, not just `SKILL.md`:

```bash
cp -a /path/to/dockerfile-generator .claude/skills/
```

Alternatively, point the wrapper at an upstream checkout:

```bash
DOCKERFILE_GENERATOR_HOME=/path/to/docker-file-generator \
  bash scripts/generate.sh --project ~/src/app --dry-run
```

## macOS: bash 3.2 is too old

macOS ships `/bin/bash` 3.2. The wrapper requires bash 4.4+ and reports a
`[MISSING] bash 4.4+ required` error. Install a newer bash:

```bash
brew install bash
/opt/homebrew/bin/bash --version
```

Then invoke the scripts explicitly with that binary:

```bash
/opt/homebrew/bin/bash scripts/generate.sh --dry-run
```

Intel Homebrew installs to `/usr/local/bin/bash` instead. You can also use
Linux, WSL, or a Nix shell. Do not rely on `#!/usr/bin/env bash` resolving to the
new version unless it is first in `PATH`.

## `permission denied`

Make the scripts executable:

```bash
chmod +x scripts/generate.sh scripts/install.sh scripts/verify.sh tests/smoke.sh
```

You can always invoke them through `bash`, which does not require the executable
bit:

```bash
bash scripts/generate.sh --help
```

## `Docker` or `hadolint` missing

Generation works without them; verification is skipped. Use `--fast` to make
that explicit:

```bash
bash scripts/generate.sh --project ~/src/app --no-dockerfile-2 --fast
```

Tell the user that build and lint checks were not run. If they want them, install
Docker and hadolint and rerun without `--fast`.

## `shellcheck: command not found`

Shellcheck is optional and is not used by the skill at runtime. The project's
syntax check uses `bash -n` only. Install shellcheck separately if you want
stricter shell linting.

## Wrong language detected

Run a preview to see the decision:

```bash
bash scripts/generate.sh --project ~/src/app --dry-run
```

Then:

- add the expected marker file (for example `go.mod`, `requirements.txt`, or
  `Cargo.toml`)
- remove a stale marker file that belongs to another stack
- override `PORT` and `HEALTH` if only those are wrong
- use `dockerfile.yaml` for Python-routed configuration
- for Bash-owned modes, use `dockerfile.conf` and environment variables

If the project legitimately contains multiple apps, run `--all` from the
monorepo root or generate each app separately. Do not expect one Dockerfile to
serve two unrelated runtimes.

## `Dockerfile.release` was not generated

Not every language/target supports a release or package-registry install. Use
`Dockerfile` if that is sufficient, or pass `--no-dockerfile-2` to make the
intent explicit. Check the generator output for the reason.

## I need the files that were overwritten

Every write run backs up existing generated files first and prints:

```text
[dockerfile-generator] backup: /home/me/.local/state/dockerfile-generator/backups/123456789/20261024-101500-4242
```

Copy the files back from that directory. If `XDG_STATE_HOME` is set, the backup
root is `$XDG_STATE_HOME/dockerfile-generator/backups/` instead. Backups are
never placed inside the project, so they cannot leak into the Docker build
context.

To prevent the overwrite instead of recovering from it, use `--no-clobber`:

```bash
bash scripts/generate.sh --project ~/src/app --no-clobber
```

## `--check` exits 2

Exit `2` means there is no `Dockerfile` baseline yet. Generate once without
`--check`, review the file, then rerun:

```bash
bash scripts/generate.sh --project ~/src/app --no-dockerfile-2 --fast
bash scripts/generate.sh --project ~/src/app --check
```

## `--check` reports drift

The existing `Dockerfile` no longer matches current detection. Review the
difference, then either regenerate or keep the hand-written file and document
why. `--check` compares selected instruction groups (`FROM`, `EXPOSE`,
`HEALTHCHECK`, `ENTRYPOINT`, `CMD`, `USER`, `STOPSIGNAL`, `LABEL`, `VOLUME`,
`ARG`, `ENV`, `RUN`), OCI `LABEL` continuation lines, `.dockerignore`, and any
existing `Dockerfile.release` / `Dockerfile.release.dockerignore`. It ignores `COPY`, `WORKDIR`, and
comments, so use `git diff` for a full review. It is a detection consistency
check, not a lint.

## `--all cannot be combined with --compose`

Run `--all` first, then run `--compose` separately in each application directory.
This avoids ambiguous ownership of a monorepo-level Compose file.

## `--dry-run and --check cannot be used together`

They have different purposes. Use `--dry-run` to preview generation and
`--check` to verify an existing `Dockerfile`.

## The path contains spaces

Quote it:

```bash
bash scripts/generate.sh --project "/home/me/My App" --dry-run
```

The wrapper uses quoted paths and handles spaces. If you are calling the
vendored upstream wrapper directly, quote there too.

## The installer says the destination exists

The installer refuses to overwrite by default. Preview first:

```bash
bash scripts/install.sh --platform claude --scope project --dry-run
```

Then replace only when intentional:

```bash
bash scripts/install.sh --platform claude --scope project --force
```

## The installer refuses the destination as unsafe

The installer rejects destinations that would be destructive or recursive:

- `/` and top-level system directories such as `/usr`, `/etc`, or `/home`
- your home directory itself
- the skill source directory
- a directory inside the skill source
- a destination that contains the skill source

The same check applies to `--project-root`. If the repository root itself is a
system directory or your home directory, use `--scope global` instead.

Choose a normal skills path or an explicit sibling directory:

```bash
bash scripts/install.sh --platform claude \
  --target /path/to/repo/.claude/skills/dockerfile-generator
```

## `--platform all` stops because one destination exists

This is deliberate. The installer preflights every destination before writing
anything, so a conflict does not leave a partially installed set. Review the
listed paths, then rerun with `--force` if replacing all of them is intended:

```bash
bash scripts/install.sh --platform all --scope project --force
```

Use `--dry-run` to preview the full set without writing.

## Uninstall refuses to remove a directory

`--uninstall` only removes a directory that contains a `dockerfile-generator`
`SKILL.md`. This prevents an accidental `rm -rf` on an unrelated folder. Inspect
the path, then use `--force` only if you are certain:

```bash
bash scripts/install.sh --platform claude \
  --target ~/.claude/skills/dockerfile-generator --uninstall
```

## `unexpected argument`

The wrapper accepts only one positional project directory. Use `--project` for
clarity, and pass generator flags separately:

```bash
bash scripts/generate.sh --project ~/src/app --no-dockerfile-2 --fast
```

## GitHub Copilot global install fails

Copilot has no official user-level skills directory. Use project scope:

```bash
bash scripts/install.sh --platform copilot --scope project
```

Or install the generic layout into the repository with
`--platform generic --scope project`.

## The agent does not see the skill

Check the agent's native path in `README.md` and verify the folder contains
`SKILL.md` at its root, not nested one level deeper:

```text
.claude/skills/dockerfile-generator/SKILL.md
```

not:

```text
.claude/skills/dockerfile-generator/dockerfile-generator/SKILL.md
```

Also confirm the agent supports the Agent Skills format. For older versions, use
the matching file in `adapters/`.

## Windows

Use WSL with bash 4.4+ and Python 3.10+. Native Git Bash may not provide a
compatible bash or GNU tar. The vendored runtime is a Bash/Python tool.

## Verifying the skill itself

Run the full local check:

```bash
make verify
```

or, without `make`:

```bash
bash scripts/verify.sh
```

This runs `bash -n` on every shell script and then the smoke suite. The suite
covers all 15 targets, backup and `--no-clobber` behavior, `--check` exit codes,
installer guards, and version consistency. It does not require Docker.

## Licensing

This package is MIT licensed, including the generated `vendor/` snapshot. See
`NOTICE` and `vendor/UPSTREAM.txt`.
