# VERIFY CHECKLIST — Haskell (12 Steps, Production-Grade)

## Step 1 — BUILD `docker build -t my-hs-app:1 .`
EXPECT green (first build SLOW — snapshots, Step 10 — normal).

## Step 2 — RUN `-p 8080:8080` stays up.

## Step 3 — HEALTH mapped path (or dropped block).

## Step 4 — LOGS (Warp/Serving line + port = PEN).

## Step 5 — TESTS (`stack test`) outside.

## Step 6 — NO TOOLCHAIN (`which ghc` → CLEAN).

## Step 7 — LAYOUT (`ls /app` = binary + data-files only).

## Step 8 — NON-ROOT.

## Step 9 — SIZE (~80-120MB).

## Step 10 — POLITE STOP (tini).

## Step 11 — SCAN (trivy 0 HIGH/CRITICAL).

## Step 12 — CLEAN.
## PLUS: ldd proof (`ldd` libs ⊆ installed — Step 5 ritual);
## data-files proof (Paths_* resolves — Step 7);
## RTS proof (multi-core used? `+RTS -N` present — Step 9!).
