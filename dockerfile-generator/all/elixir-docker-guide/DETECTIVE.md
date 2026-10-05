# ELIXIR DOCKER DETECTIVE — 10 Steps for ANY Elixir Application

## Step 1 — Project Files (mix.exs / mix.lock)

```bash
ls mix.exs mix.lock .tool-versions 2>/dev/null
```

- `mix.exs` = the card (app name, version, deps). `mix.lock` = receipt.
- `.tool-versions` (asdf) may pin `elixir 1.17-otp-26` + `erlang 26`.

---

## Step 2 — Elixir + OTP Versions

```bash
grep -E "elixir:|@version" mix.exs | head -3; cat .tool-versions 2>/dev/null
```

- `~> 1.17` + OTP 26 → builder `elixir:1.17-alpine` (major.minor only, follows project).
- OTP major MUST match between builder and runner (releases embed it!).

---

## Step 3 — Release Config (THE Elixir question)

```bash
grep -rn "releases:\|@impl.*Release\|release" mix.exs config/ 2>/dev/null | head -5; ls rel/ 2>/dev/null
```

- `mix release` section in mix.exs → the app ships as a RELEASE
  (self-contained: ERTS + code, start with `bin/server start`).
- No release config → plain `mix run --no-halt` (dev-style, not for boxes —
  add a release first, then continue here).

---

## Step 4 — MIX_ENV (baked at BUILD, not runtime!)

```bash
grep -rn "MIX_ENV\|config_env\|import_config" config/ mix.exs 2>/dev/null | head -8
```

- `MIX_ENV=prod mix release` — the environment is FROZEN INTO the
  release at build time. Unlike Node's NODE_ENV (runtime switch),
  you cannot change it with `-e` later. Get it right in Dockerfile.

---

## Step 5 — Port

```bash
grep -rn "port\|PORT\|http:" config/ lib/ 2>/dev/null | grep -vi test | head -5
```

- Phoenix default: **4000** (`config :app, port: 4000` or
  `PHX_PORT`/`PORT` env read in `runtime.exs`).
- What you use: `EXPOSE 4000` (PEN = `Serving on` log line).

---

## Step 6 — Health

```bash
grep -rn "health\|/ping\|/up\|/live" lib/ 2>/dev/null | head -5
```

- Phoenix 1.7+: check for a health controller; else hand-mapped router
  entry or skip. Releases answer fast — 10s grace is plenty.

---

## Step 7 — Secrets (runtime.exs reads ENV at BOOT)

```bash
grep -rn "System.get_env\|fetch_env!" config/runtime.exs 2>/dev/null | head -10
```

- `config/runtime.exs` runs at RELEASE BOOT (not build!) — every
  `System.fetch_env!("X")` there = REQUIRED `-e X` at `docker run`.
  Missing one = boot crash with the variable's NAME in the error (loud!).

---

## Step 8 — Assets (Phoenix digest)

```bash
ls assets/ 2>/dev/null; grep -E "esbuild|tailwind|assets.deploy" mix.exs 2>/dev/null | head -3
```

- `mix assets.deploy` runs INSIDE the builder (needs node? modern
  Phoenix uses standalone esbuild/tailwind — no node needed. OLD
  setups need node in builder — check `assets/package.json`!).

---

## Step 9 — Database (migrations at BOOT, not build!)

```bash
grep -rn "migrate\|Ecto.Migrator" lib/*release* lib/ 2>/dev/null | head -5
```

- `bin/server` should `eval "App.Release.migrate"` BEFORE start
  (release module pattern). DB URL via `-e DATABASE_URL`.
  NEVER bake the database address.

---

## Step 10 — Deps Get (outside proof)

```bash
mix deps.get --only prod 2>&1 | tail -2 && mix compile 2>&1 | tail -2
```

- Green outside = versions + OTP proven. The Dockerfile repeats
  with `MIX_ENV=prod` prefixed (frozen in, Step 4).
