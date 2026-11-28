# VERIFY CHECKLIST — Swift (12 Steps, Production-Grade)

## Step 1 — BUILD `docker build -t my-swift-app:1 .`
EXPECT green. ERROR tools mismatch -> Step 2 tags. ERROR C-target -> Step 7 libs.

## Step 2 — RUN `docker run -d -p 8080:8080 --name my-swift-app my-swift-app:1`
EXPECT stays up.

## Step 3 — HEALTH `curl -s localhost:8080/health`
EXPECT ok-shape (or mapped path). 404 -> map it or delete block (Step 5).

## Step 4 — LOGS `docker logs my-swift-app`
EXPECT `Server starting` + port (= PEN).

## Step 5 — TESTS OUTSIDE `swift test`
EXPECT green — PLUS Step 10 Linux check (macOS-green lies sometimes!).

## Step 6 — NO TOOLCHAIN `which swift` in box → CLEAN (binary only).

## Step 7 — LAYOUT `ls /app` = binary only (no Sources/, no .build/).

## Step 8 — NON-ROOT (`id` ≠ 0).

## Step 9 — SIZE (~100-150MB slim + binary).

## Step 10 — POLITE STOP (~instant via tini).

## Step 11 — SCAN `trivy image` (0 HIGH/CRITICAL).

## Step 12 — CLEAN (stop + rm).
