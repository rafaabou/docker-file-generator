---
inclusion: auto
---

# Dockerfile generation

Use the `dockerfile-generator` skill for containerization tasks instead of
writing a Dockerfile from scratch. The skill lives at
`.kiro/skills/dockerfile-generator/` in this repository (global:
`~/.kiro/skills/dockerfile-generator/`).

```bash
# Preview
bash .kiro/skills/dockerfile-generator/scripts/generate.sh --dry-run

# Fast Dockerfile-only pass
bash .kiro/skills/dockerfile-generator/scripts/generate.sh --no-dockerfile-2 --fast

# Full output, including Dockerfile.release where supported
bash .kiro/skills/dockerfile-generator/scripts/generate.sh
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
This steering file is a fallback for Kiro versions that do not load the native
`.kiro/skills/dockerfile-generator/SKILL.md` layout.
