# RUST DOCKER DETECTIVE — 10 Steps for ANY Rust Application

Run these in ANY Rust application folder to gather all information needed for a Dockerfile.

## Step 1 — Starter File + Binary Name ([[bin]])

```bash
grep -A 2 '\[\[bin\]\]' Cargo.toml
```

- What you see: `path = "src/main.rs"`, `name = "product-service"`
- What you use: the box runs `./product-service` (compiled machine).
  Rust is never interpreted — cargo COMPILES the starter into a binary.

---

## Step 2 — Edition + Special Pins (kitchen choice)

```bash
grep -E '^edition|^rust-version' Cargo.toml; grep -n 'git\s*=' Cargo.toml | head -5
```

- What you see: `edition = "2021"`, maybe `wasmtime = { git = "..." }`
- What you use: `FROM rust:1.89-alpine`.
- RULE: musl links the final binary statically, so the builder needs
  `musl-dev pkgconfig openssl-dev openssl-libs-static` (openssl-dev
  alone fails the real build with "cannot find -lssl"). Native-code
  `git =` deps that refuse musl are the only reason to switch the
  builder to a glibc image — try alpine first, it is the default.

---

## Step 3 — Receipt (Cargo.lock)

```bash
ls -la Cargo.lock
```

- What you see: the file exists (auto-generated, never hand-edited)
- What you use: `cargo build --release --locked`
  (`--locked` = obey receipt, refuse on mismatch — Rust's `npm ci`).

---

## Step 4 — Port Number

```bash
grep -rn "bind\|port\|listen\|serve(" --include="*.rs" src/ | grep -vi test | head -8
```

- What you see: `port: 3002` + `TcpListener::bind(format!("0.0.0.0:{}", self.port))`
- What you use: `EXPOSE 3002` (PEN — written in code).
- Check `0.0.0.0` (Docker-ready) vs `127.0.0.1` (box-shut — must fix
  in code, not in Docker). Reject URL-numbers you CALL (neighbors).

---

## Step 5 — Settings (env::var hunt)

```bash
grep -rhoP 'env::var\("\w+"\)|var\("\w+"\)' --include="*.rs" src/ | sort -u
```

- What you see: `var("WASM_RULE_ENGINE_PATH")`, `env::var("AI_SERVICE_URL")`
- What you use: with `unwrap_or` backup = optional (bake default or
  omit); bare `expect`/`unwrap` = required → `-e` flags at run.
- ALSO: `APP_VERSION`-style vars read in routes — same collection.

---

## Step 6 — Health Endpoint

```bash
ls src/routes/ 2>/dev/null; grep -rn "health\|/ping\|/ready" --include="*.rs" src/ | head -5
```

- What you see: `health.rs` returning `{"status":"ok"}`
- What you use: `/health` in HEALTHCHECK. None → skip block.

---

## Step 7 — TLS Client? (reqwest/reqwest-rustls)

```bash
grep -E 'reqwest|hyper|openssl|rustls' Cargo.toml
```

- Match → builder needs `musl-dev pkgconfig openssl-dev
  openssl-libs-static` (headers + static libs for the musl link),
  runner needs `tini ca-certificates wget openssl` (knock tool +
  trust book + runtime lib).
- `rustls` instead of openssl → pure Rust TLS; the runtime `openssl`
  package stays anyway (harmless, one line).
  Know which one — it decides two RUN lines.

---

## Step 8 — Data Files (relative-path trap)

```bash
ls -la tests/*.wasm assets/ data/ models/ 2>/dev/null; grep -rn '\./tests\|"assets/\|"data/' --include="*.rs" src/ | head -5
```

- What you see: e.g. 4.1MB `tests/rule_engine.wasm` + default path
  `./tests/rule_engine.wasm` (RELATIVE!).
- What you use: explicit `COPY tests/rule_engine.wasm` in BOTH stages
  to the IDENTICAL relative spot + carve `!tests/rule_engine.wasm`
  out of `.dockerignore` (standard rust ignores gut `tests/`!).

---

## Step 9 — Framework (start-shape confirmation)

```bash
grep -E '"(actix-web|axum|rocket|warp|salvo)"' Cargo.toml
```

- actix-web → `#[actix_web::main]`, binds via TcpListener (Step 4).
- axum → `axum::serve(listener)`, same pattern.
- rocket → `#[launch]`, `ROCKET_PORT` env overrides config.
- All end at ONE binary — framework never changes the Dockerfile
  shape, only the port/health defaults.

---

## Step 10 — Tests (prove the toolchain)

```bash
cargo test 2>&1 | tail -3
```

- EXPECT: green (also proves the pinned toolchain compiles wasmtime
  deps — needs network for git deps on first run).
- Tests run on host/CI. `[dev-dependencies]` (env_logger etc.) never
  ship — `--locked` release build ignores them automatically.
