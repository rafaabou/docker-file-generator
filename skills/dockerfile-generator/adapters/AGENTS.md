# Dockerfile generation

When a task asks you to containerize an application, add or refresh a
Dockerfile, generate `compose.yaml`, add Dockerfiles to a monorepo, or validate
Dockerfile generation, use the `dockerfile-generator` skill instead of writing a
Dockerfile from scratch.

If the skill is installed in this repository, run:

```bash
bash .agents/skills/dockerfile-generator/scripts/generate.sh --dry-run
bash .agents/skills/dockerfile-generator/scripts/generate.sh --no-dockerfile-2 --fast
```

For a global install, replace `.agents/skills` with `~/.agents/skills`.

Rules:

1. Run `--dry-run` first when the repository already has `Dockerfile-1`,
   `Dockerfile-2`, `.dockerignore*`, or `compose.yaml`.
2. Do not overwrite a hand-written Dockerfile without showing the user the
   planned change. Use `--no-clobber` when existing files must be preserved.
3. Use `--no-dockerfile-2 --fast` for a fast Dockerfile-1-only pass.
4. Writes are backed up by default under
   `${XDG_STATE_HOME:-$HOME/.local/state}/dockerfile-generator/backups/`; keep
   the printed `backup:` path until the output has been reviewed.
5. After generation, inspect the output and run `--check` if a Dockerfile-1
   already exists. Exit `2` means there is no baseline yet, not drift.
6. Never edit `.agents/skills/dockerfile-generator/vendor/` by hand.

The skill supports 15 targets: Python, Go, Node.js, Rust, Java, Kotlin, Ruby, C#,
PHP, Swift, Scala, Elixir, Clojure, Haskell, and SPA frameworks.
