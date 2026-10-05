# RUST DOCKER GUIDE — ALL IN ONE
# Production-Grade Dockerfiles for ANY Rust Application

---

# PART 1: RECONNAISSANCE — 10 Steps (see DETECTIVE.md)

1. `[[bin]]` in Cargo.toml → starter file + machine name → box runs
   `./<name>` (compiled, never interpreted).
2. edition + `git =` pins → kitchen: `rust:1.89-alpine`.
   musl links statically — builder needs `musl-dev pkgconfig
   openssl-dev openssl-libs-static` (openssl-dev alone fails
   with "cannot find -lssl").
3. `Cargo.lock` present → `cargo build --release --locked`.
4. `bind|port|listen` in src/ → port → EXPOSE (often PEN);
   demand `0.0.0.0`, reject URL-numbers you call.
5. `env::var("X")` list → `-e` flags (`unwrap_or` = optional).
6. routes health file → HEALTHCHECK path (none → skip).
7. reqwest/hyper/openssl vs rustls → TLS pair per kitchen
   (openssl: headers in builder + libs in runner; rustls: nothing).
8. Relative-path data files (.wasm!) → COPY in BOTH stages to the
   identical spot + carve out of `.dockerignore`.
9. Framework (actix/axum/rocket) → port/health defaults only;
   shape never changes (one binary).
10. `cargo test` on host (proves toolchain + git deps resolve).

---

# PART 2: TEMPLATES (see *-DOCKERFILE files)

- **ACTIX-DOCKERFILE** — workshop (musl + TLS static libs) →
  alpine:3.24.1 runner (tini+ca-certificates+wget+openssl), binary +
  wasm carried over, guest user, 20s start grace, guard+machine
  ENTRYPOINT. Cache-trap guard: touch crate sources before the final
  build or cargo ships the EMPTY dummy main (bug-042).
  Source proof: product-service :3002.
- **AXUM-DOCKERFILE** — identical shape, port default 3000.

---

# PART 3: DOCKERIGNORE (see DOCKERIGNORE-TEMPLATE)

Never pack: `target/` (GBs!), `.git/`, docs, tests — WITH the
wasm carve-out (`!tests/rule_engine.wasm`) when Step 8 applies.
The relative-path trap is Rust's #1 Docker killer.

---

# PART 4: VERIFY (see VERIFY-CHECKLIST.md, 12 steps)

build (slow first time = normal) → run → health → bind log
(`0.0.0.0`, not 127) → cargo test outside → no workshop in box →
wasm present → non-root → size ~100-200MB → polite stop → scan.

---

# PART 5: ERRORS (see ERROR-CATALOG.md)

Build: git source w/o git, openssl-sys w/o headers, lock drift,
empty dummy binary (stale mtime — touch before final build),
"cannot find -lssl" (missing openssl-libs-static). Runtime:
missing wasm (both stages + carve-out), TLS handshake (trust pair),
refused (port/bind/path), short start-period vs WASM warmup.
