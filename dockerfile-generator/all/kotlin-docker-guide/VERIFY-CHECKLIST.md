# VERIFY CHECKLIST — Kotlin (mirrors Java, Ktor notes)
## 1 BUILD `docker build -t my-kt-app:1 .` (green; fat jar in build/libs).
## 2 RUN `-p 8080:8080` (stays up; JVM wake 20-60s normal).
## 3 HEALTH `curl localhost:8080/health` (hand-mapped — 404 = fix path or drop block).
## 4 LOGS (Ktor `Responding at http://0.0.0.0:8080` = PEN).
## 5 TESTS `./gradlew test` outside.
## 6 NO-JDK (`which javac` → CLEAN).
## 7 LAYOUT (`ls /app` = app.jar only).
## 8 NON-ROOT (`id` ≠ 0).
## 9 MEMORY (stable, no 137).
## 10 POLITE STOP (~instant via tini).
## 11 SCAN (trivy 0 HIGH/CRITICAL).
## 12 CLEAN (stop + rm).
