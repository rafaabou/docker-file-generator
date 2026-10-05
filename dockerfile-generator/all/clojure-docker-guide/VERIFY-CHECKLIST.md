# VERIFY CHECKLIST — Clojure (12 Steps, Production-Grade)

## Step 1 — BUILD `docker build -t my-clj-app:1 .`
EXPECT green + standalone jar. ERROR no :build alias (tools.deps) -> add it.

## Step 2 — RUN `-p 3000:3000` stays up (SLOW boot without :aot — wait 60s!).

## Step 3 — HEALTH mapped path (or drop block).

## Step 4 — LOGS Jetty `Started` + port (= PEN, Ring default 3000).

## Step 5 — TESTS (`lein test`) outside.

## Step 6 — NO-JDK (`which javac` → CLEAN).

## Step 7 — LAYOUT (`ls /app` = app.jar only) + jar-tf (no nrepl inside!).

## Step 8 — NON-ROOT.

## Step 9 — MEMORY (no 137 — heavy boot needs MaxRAM).

## Step 10 — POLITE STOP (tini).

## Step 11 — SCAN (trivy 0 HIGH/CRITICAL).

## Step 12 — CLEAN.
## PLUS: AOT check (boot time matches Step 8 expectation: :aot=all fast,
## no-aot slow — grace must cover it).
