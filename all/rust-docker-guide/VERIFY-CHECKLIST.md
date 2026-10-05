# VERIFY CHECKLIST — Rust (12 Steps, Production-Grade)

## Step 1 — BUILD

```bash
docker build -t my-rust-app:1 .
```

EXPECT: green (first build slow: compiles deps — minutes, normal)
ERROR openssl-sys -> add musl-dev pkgconfig openssl-dev openssl-libs-static (Step 7)
ERROR "cannot find -lssl" -> openssl-libs-static missing from builder
ERROR git source -> builder needs git + network (Step 2)

## Step 2 — RUN

```bash
docker run -d -p 3002:3002 --name my-rust-app my-rust-app:1
```

EXPECT: stays up
ERROR instant exit -> check `docker logs` (missing wasm? panic message tells)

## Step 3 — HEALTH

```bash
curl -s localhost:3002/health
```

EXPECT: `{"status":"ok",...}`

## Step 4 — LOGS (bind proof)

```bash
docker logs my-rust-app
```

EXPECT: bind on `0.0.0.0:3002` (not 127.0.0.1 — box-shut otherwise)

## Step 5 — TESTS OUTSIDE

```bash
cargo test
```

EXPECT: green — proves toolchain + git deps resolve

## Step 6 — PROOF NO WORKSHOP IN BOX

```bash
docker run --rm my-rust-app:1 ls /app
```

EXPECT: binary + (maybe) wasm file ONLY. No src/, no Cargo.toml, no target/
BAD: sources visible -> COPY --from wrong (copied /app instead of binary)

## Step 7 — WASM PRESENT (if Step 8 applied)

```bash
docker run --rm my-rust-app:1 ls -la tests/
```

EXPECT: the .wasm file with real size (MBs, not bytes)

## Step 8 — NON-ROOT

```bash
docker exec my-rust-app id
```

EXPECT: non-root (alpine `app` user, ENTRYPOINT `/sbin/tini`)

## Step 9 — SIZE

```bash
docker images my-rust-app:1
```

EXPECT: ~100-200MB (slim + binary). Builder's ~2GB must NOT travel.

## Step 10 — POLITE STOP

```bash
time docker stop my-rust-app
```

EXPECT: ~1-2s (tini). 10s hang -> ENTRYPOINT broken.

## Step 11 — SCAN

```bash
trivy image my-rust-app:1
```

EXPECT: 0 HIGH/CRITICAL (alpine:3.24.1 stays fresh — rebuild monthly)

## Step 12 — CLEAN

```bash
docker stop my-rust-app && docker rm my-rust-app
```
