# HASKELL DOCKER DETECTIVE — 10 Steps (compiled-binary family)

## Step 1 — Build File (stack or cabal?)

```bash
ls stack.yaml *.cabal package.yaml 2>/dev/null
```

- `stack.yaml` → STACK template. `*.cabal`/`package.yaml` alone → CABAL.
- `package.yaml` (hpack) GENERATES the .cabal — edit the yaml, not the output!

---

## Step 2 — Binary Name (THE Haskell question — verify locally!)

```bash
grep -E "^executable |main-is:" *.cabal package.yaml 2>/dev/null | head -6
```

- `executable myapp` + `main-is: Main.hs` → binary `myapp`.
- PATH MOVES by tool/version: stack install dir, cabal dist-newstyle.
  PROOF RITUAL (never skip!):
  - stack: `--local-bin-path /app/bin` FORCES the path (template does this).
  - cabal: `find dist-newstyle -name myapp -type f -executable` AFTER
    a local build. COPY exactly what `find` shows.

---

## Step 3 — Resolver / GHC Pin

```bash
grep -E "^resolver:" stack.yaml 2>/dev/null; grep -E "^tested-with|^  GHC" *.cabal 2>/dev/null | head -3; ghc --version 2>/dev/null
```

- `resolver: lts-22.31` → GHC 9.6.x → builder `haskell:9.6` (else `haskell:9.4`).
- Mismatch (code wants 9.2, builder has 9.6) = exotic type errors.
  Pin builder to resolver, not `latest`.

---

## Step 4 — Port + Health

```bash
grep -rn "run \|port\|PORT\|8080\|3000\|health\|/ping" src/ app/ 2>/dev/null | head -8
```

- Scotty `scotty 8080`, Warp `run 8080`, Yesod `warp 3000`-ish.
- Default guess: **8080** (PENCIL until the `Serving on`/`Warp` log).
- Health hand-mapped (no actuator in Haskell!) — else skip.

---

## Step 5 — ldd Ritual (THE systems step — no guessing libs!)

```bash
ldd $(find dist-newstyle .stack-work -name YOUR_BINARY -type f 2>/dev/null | head -1)
```

- Output lists EVERY system lib the binary needs (`libgmp.so`,
  `libssl.so`, `libz.so`...). EACH becomes a runner install line:
  `gmp`, `openssl`, `zlib`... PROOF, not folklore!

---

## Step 6 — TLS Client?

```bash
grep -rn "http-client\|wreq\|req \|http-conduit" *.cabal package.yaml src/ 2>/dev/null | head -5
```

- Match → runner needs `ca-certificates` (+ `openssl` per ldd Step 5).
- Pure-serving app → drop both.

---

## Step 7 — Data Files (embedded or not?)

```bash
grep -rn "getDataFileName\|Paths_.*getDataDir\|embedFile" src/ *.cabal 2>/dev/null | head -5
```

- Cabal `data-files:` + `Paths_*` = files expected BESIDE the binary
  → COPY them to the identical relative spot (same trap as Rust .wasm!).
- `file-embed` (compiled IN) → nothing to ship. Know which!

---

## Step 8 — Tests

```bash
stack test 2>&1 | tail -3 || cabal test 2>&1 | tail -3
```

- Green outside = resolver proven. Test suites never ship.

---

## Step 9 — RTS Threads (THE Haskell performance trap!)

```bash
grep -rn "+RTS\|-N\|threaded" *.cabal package.yaml src/ 2>/dev/null | head -3
```

- GHC binaries are SINGLE-THREADED unless built `threaded` AND run
  with `+RTS -N`. Check BOTH (cabal `ghc-options: -threaded` + CMD args).
  A 16-core box running 1 thread = silent 15/16 waste!

---

## Step 10 — Snapshot Warmth (first build is SLOW)

- Stackage snapshots download GBs on first build — NORMAL (10-30 min
  for big resolvers!). Cache the deps layer (template order) so it
  happens ONCE. CI should warm it, not every dev laptop.
