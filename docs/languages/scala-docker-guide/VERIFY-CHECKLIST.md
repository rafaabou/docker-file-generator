# VERIFY CHECKLIST — Scala (12 Steps, Production-Grade)

## Step 1 — BUILD `docker build -t my-scala-app:1 .`
EXPECT green + dist zip (Play) / stage dir (packager) / package jar (plain) in target.

## Step 2 — RUN `-p 9000:9000` (Play) or YOUR port; stays up.

## Step 3 — HEALTH mapped path (no actuator exists — 404 = fix or drop).

## Step 4 — LOGS `Listening for HTTP` + port (= PEN). Akka: artery port too!

## Step 5 — TESTS `sbt test` outside.

## Step 6 — NO-JDK (`which javac` → CLEAN).

## Step 7 — LAYOUT (`ls /app` = app.jar only).

## Step 8 — NON-ROOT.

## Step 9 — MEMORY (stable, no 137 — MaxRAM respected).

## Step 10 — POLITE STOP (tini).

## Step 11 — SCAN (trivy 0 HIGH/CRITICAL).

## Step 12 — CLEAN.
## PLUS: mainClass sanity (`jar tf app.jar | grep YOUR/Main`) + secret-scan
## (no play secret baked: Dockerfile-1 holds `# ARG <KEY> (secret-like...)`, pass via -e/--build-arg).
