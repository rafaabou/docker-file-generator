# create-dockerfile.sh - What changed after the guides

The `python-docker-guide/` and `go-docker-guide/` teach the original rules.
The universal `create-dockerfile.sh` has moved past them. Differences:

- Lock files (`go.sum`, `Cargo.lock`, `composer.lock`, `mix.lock`,
  `package-lock.json`, `uv.lock`, `poetry.lock`, `Pipfile.lock`, `pdm.lock`,
  `bun.lockb`, `yarn.lock`, `pnpm-lock.yaml`) are copied only when they
  exist. The guides show unconditional COPY lines that crash without lock files.
- `npm ci` runs only with a lock file, else `npm install`. pnpm/yarn/bun
  detected by lockfile. Python managers detected by lockfile:
  `uv.lock` > `poetry.lock`/`[tool.poetry]` > `Pipfile.lock`/`Pipfile` >
  `pdm.lock` > `requirements*.txt` variants > `pyproject.toml`.
  Go `vendor/modules.txt` builds with `-mod=vendor`. Rust `.cargo/config.toml`
  is copied before dependency fetch. Monorepo covers all 15 (14 langs + SPA detector).
- Service-local copies (`chartmuseum/`, `virtual-worker/`, `virtual-customer/`,
  `store-front/`, `store-admin/`) are byte-identical to the root script
  (*.pre-refresh kept). Guide originals (`go-docker-guide/`,
  `python-docker-guide/`) are frozen teaching snapshots, intentionally untouched.
- Rust workspaces build with `--package` (no fake `src/main.rs` trick).
- Wrappers win: `mvnw`/`gradlew` used when present.
- Base images follow project version files (`.nvmrc`/`.node-version`,
  `.python-version`, `Pipfile` python_version, `rust-toolchain.toml`,
  `.java-version`).
- Base images are pinned (`alpine:3.24.1` etc.). Package installs inside
  (`apk add`, `apt-get install`) intentionally float - pinned package
  versions rot when repos update; hadolint pin rules are accepted noise.
- Private registry files (`.npmrc`, `pip.conf`, `auth.json`, `settings.xml`)
  become BuildKit secret mounts, never image layers. NEXT STEPS prints the
  exact `--secret` flags for the files actually found.
- Overrides: `PORT=` / `HEALTH=` env, `dockerfile.conf` file, `--init`
  to generate it, `EXTRA_COPY=` / `EXTRA_RUN=` escape hatches.
- Old `create-go-dockerfile.sh` / `create-python-dockerfile.sh` are
  deprecated (banner inside). Use the universal script.
- Version files honored: `go.mod`, `.nvmrc`, `.python-version`,
  `pyproject.toml` (requires-python), `rust-toolchain.toml`,
  `.java-version`, `.ruby-version`, `.tool-versions` (ruby/elixir/nodejs/
  python lines), `composer.json` (php platform). Specific files beat
  `.tool-versions` when both exist.
- Base-image defaults stay frozen on purpose (ruby 3.2, elixir 1.15,
  php 8.2, swift 5.10, python 3.12.4). Blind bumps break working
  projects; declare your version in a file above to move forward.
- Micronaut Java: gradle builds `shadowJar` (`*-all.jar`), maven `package`
  already yields a runnable fat jar. Quarkus uses the quarkus-app runner.

- `setup.py`/`setup.cfg` legacy projects install via setuptools (sources-aware).
  `environment.yml` builds a conda env (`continuumio/miniconda3`, Debian tail).
- `Gemfile.lock` BUNDLED WITH pins bundler; `vendor/cache` installs `--local`.
- `packageManager` pins the pnpm/yarn/bun global (corepack for yarn 2+).
- PHP `ext-redis/swoole/pcov` install via pecl (bundled exts unchanged).
- Rust/Go Dockerfile-2 falls back from `.zip` to `.tar.gz` release assets.
- `--check` verifies Dockerfile-1 against detection (exit 1 on drift, 2 without
  baseline). Every D1 image carries OCI `title/source/revision` labels.

- `--all` forwards `--check`/`--fast` to children; `--all --check` aggregates
  per-app drift via the parent `<app>.Dockerfile-1` baselines (`CHECK_BASE`).
- Spring `/actuator/health` and Quarkus `/q/health` replace the bare default.
- `.nvmrc` `lts/jod|iron|krypton` maps to 22/20/24. Conda honors `prefix:`.
- C#/Swift/Haskell Dockerfile-2 falls back from `.zip` to `.tar.gz`.
- `.bundle/config` rides a BuildKit secret mount in Ruby D1 + D2 (same
  `.npmrc` pattern). PHP D2 reuses the D1 `auth.json` mount. Both ids are
  wired into the NEXT STEPS hint and compose secrets.

- Env names ship as ARG/ENV passthrough (secret-like left commented, cap 10).
- Vue/Vite static sites get an nginx variant (server ambiguity stays server).
- Python detection covers requirements variants via one shared helper.
- Root-package Cargo workspaces use the manifest name, not the directory.
- STOPSIGNAL pins via conf/env (validated, empty = SIGTERM default).
  EXTRA_DIRECTIVES inserts allowlisted lines before ENTRYPOINT, hard error
  otherwise. MAINTAINER stays out (deprecated); ADD stays manual (hatch).

- Vue CLI entry (public/index.html) detected as SPA, not server.
- Static runtimes receive ARG lines only - no dead ENV past the nginx FROM.

- Swift runtime has WORKDIR /app so env passthrough anchors there too.

- SPA health comes from nginx.conf exact location blocks; USER nginx only
  on unprivileged ports (root stays + WARN otherwise, proven live).
- Harness: want() takes an optional partition key so parallel workers keep
  producer/consumer verdicts together; _need() turns missing-producer files
  into SKIP (not FAIL) under --filter; SKIP rows are exactly-once in all
  4 modes. NOTE for future edits: never run parallel same-file edits here -
  it silently duplicated guards and broke filter accounting (caught by the
  nonsense-filter probe: must read skip=<header total>).
- nginx.conf ${VAR} placeholders get template COPY + gettext + envsubst RUN;
  plain COPY when no placeholders (negative covered by vue-spa-public).

- SPA health accepts plain prefix locations (store-front shape).

- Client-shaped apps (no port/health detected) ship lean: no HEALTHCHECK
  (marker comment instead), no default VOLUME. Actuator upgrades un-guess.
- Rust runtime ships openssl + ca-certificates (all TLS branches covered).
- Localhost env fallbacks WARN (dead inside containers).

- Dockerfile-1 ends with a commented build/run cheat-sheet (safe to delete).

- Cheat-sheet run lines carry -e per detected env (remembering aid).
- .dockerignore-2 excludes secret files exactly like -1.

- compose-db-* (14 services): detection matrix (scheme=confirmed, driver+port/env=confirmed,
  driver-only/port-only=WARN, SQLite=never a container), health-gated depends_on,
  localhost->service host rewrite, build args + environment + data volumes,
  compose YAML validated with `docker compose config` when docker exists.
- compose-deps-none: no deps detected -> single app service, non-localhost defaults
  left untouched, data volumes still wired.

- rust-client-nodoor: worker shape with a client-side localhost:3001 URL default
  emits no HEALTHCHECK (marker instead), no VOLUME, no /data /logs setup,
  no -p mapping; EXPOSE stays per contract.
- rust-rebuild-touch / rust-static-openssl: final Rust build touches crate
  sources first (dummy trick would otherwise ship an empty main) and the
  builder carries openssl-libs-static (musl static link needs libssl.a).

Run `bash all/dockerfile-tests/run-all.sh` (306 cases) to prove current behavior.

Production-hardening coverage includes secure Compose binding and credential
handling, private `.env` files, PHP-FPM/nginx, .NET listen URLs, Python `src`
layouts, Ruby offline caches, exact Node locks, generic executable scripts,
Scala Java mismatch rejection, health false-positive filtering, input
validation, dry-run cleanup, D2 reproducibility warnings, explicit
`--all --compose` rejection, and service Compose security checks. The
`certify-all.sh` runner now performs real Dockerfile-1 build/run certification
for all 15 targets and records a per-target matrix. Online certification is
15/15; offline replay requires vendored/cached package indexes and dependencies.
