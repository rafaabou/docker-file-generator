# Dockerfile generation

Use the `dockerfile-generator` skill for containerization tasks instead of
hand-writing a Dockerfile. The skill lives at
`.cline/skills/dockerfile-generator/` in this repository (older Cline builds may
read `.clinerules/skills/` or `.claude/skills/`).

```bash
# Preview
bash .cline/skills/dockerfile-generator/scripts/generate.sh --dry-run

# Fast Dockerfile-only pass
bash .cline/skills/dockerfile-generator/scripts/generate.sh --no-dockerfile-2 --fast

# Full output, including Dockerfile.release where supported
bash .cline/skills/dockerfile-generator/scripts/generate.sh
```

Run `--dry-run` first when `Dockerfile`, `Dockerfile.release`, `.dockerignore*`, or
`compose.yaml` already exists. Do not overwrite a hand-written Dockerfile without
confirming the change; use `--no-clobber` to refuse overwrites. Existing
generated files are backed up automatically under
`${XDG_STATE_HOME:-$HOME/.local/state}/dockerfile-generator/backups/`; keep the
printed `backup:` path until the output is reviewed. After generation, inspect
the output and run `--check` if a Dockerfile already existed; exit `2` means
there is no baseline yet.

Do not edit the skill's `vendor/` directory; it is a generated runtime snapshot.
