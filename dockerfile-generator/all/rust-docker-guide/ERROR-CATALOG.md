# ERROR CATALOG — Rust: Common Errors + Fixes

## BUILD ERRORS (docker build)

### "failed to load source ... git@github.com" / network unreachable
FIX: wasmtime-style `git =` dep + builder without git/network.
PROOF: Step 2 grep shows `git =`; builder RUN must include `git`
and the build needs network (no `--offline` with git deps unfetched).

### "failed to run custom build command for openssl-sys"
FIX: reqwest/openssl needs compile headers. Builder needs
`musl-dev pkgconfig openssl-dev openssl-libs-static` (Detective Step 7).
PROOF: Step 7 grep matched reqwest/hyper/openssl (not rustls).

### "error: the lock file ... needs to be updated but --locked was passed"
FIX: Card and receipt disagree. Run `cargo build` (or `cargo update -p X`)
on host to re-sync Cargo.lock, then rebuild.
PROOF: `git diff --stat Cargo.lock` shows the sync.

### "cannot find -lssl" / linker errors on alpine
FIX: musl links statically — openssl-dev is headers-only. Keep the
`rust:1.89-alpine` builder and ADD `openssl-libs-static`
(bug-042: the dummy main links trivially, which hid this failure).
PROOF: real `cargo build` fails, dummy build passes.

### Container exits 0 printing nothing (empty dummy shipped)
FIX: stale-mtime trap (bug-042) — the dummy `fn main(){}` compiles
during the build with a NEW stamp, real sources arrive older, cargo
says Fresh. Touch crate sources before the final build:
`find . -path ./target -prune -o -name '*.rs' -exec touch -c {} +`.
PROOF: binary lacks all real strings; second build takes <1s (Fresh).

## RUNTIME ERRORS (docker run / curl)

### "No such file ... rule_engine.wasm" / WASM load panic
FIX: Relative-path data file never shipped. COPY it in BOTH stages to
the IDENTICAL relative spot (Detective Step 8) + carve
`!tests/rule_engine.wasm` out of `.dockerignore`.
PROOF: `docker run --rm <img> ls -la tests/` must show the file.

### TLS handshake failure calling HTTPS (ai-service, webhooks)
FIX: Runner missing trust material. Needs `tini ca-certificates wget
openssl` (Detective Step 7). The openssl package stays even for
pure-`rustls` apps (harmless).
PROOF: Step 7 grep result decides the builder line.

### "connection refused" on health
FIX (one of): `-p` vs EXPOSE mismatch; app bound `127.0.0.1`
(fix bind to `0.0.0.0` in code); HEALTHCHECK path wrong.
PROOF: `docker logs` shows the real bind line.

### Slow first knock kills the box (unhealthy loop)
FIX: `start-period` too short for WASM warmup. 20s minimum for
wasmtime apps (already in template).
PROOF: logs show `listening` AFTER the first failed knock.
