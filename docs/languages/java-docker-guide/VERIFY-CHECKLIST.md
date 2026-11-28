# VERIFY CHECKLIST — Java (12 Steps)

## Step 1 — BUILD `docker build -t my-java-app:1 .`
EXPECT green. ERROR wrong JDK -> match Step 2. ERROR thin jar -> bootJar/shadowJar.

## Step 2 — RUN `docker run -d -p 8080:8080 --name my-java-app my-java-app:1`
EXPECT stays up (slow start 20-60s is NORMAL — wait before judging).

## Step 3 — HEALTH `curl -s localhost:8080/actuator/health`
EXPECT `{"status":"UP"}`. 404 -> actuator dep missing (Step 6).

## Step 4 — LOGS `docker logs my-java-app`
EXPECT `Started Application` + `Tomcat started on port(s): 8080` (= PEN).

## Step 5 — TESTS OUTSIDE `./mvnw -B test` (or `./gradlew test`)
EXPECT green — proves toolchain.

## Step 6 — NO JDK IN BOX `docker run --rm my-java-app:1 which javac || echo CLEAN`
EXPECT `CLEAN` (JRE runner has no compiler).

## Step 7 — JAR LAYOUT `docker run --rm my-java-app:1 ls -la /app`
EXPECT exactly `app.jar` (+ `quarkus-app/` dir for Quarkus). No src/, no target/.

## Step 8 — NON-ROOT `docker exec my-java-app id`
EXPECT non-root app user.

## Step 9 — MEMORY `docker stats --no-stream my-java-app`
EXPECT stable under the box limit (MaxRAMPercentage respected, no 137).

## Step 10 — POLITE STOP `time docker stop my-java-app`
EXPECT quick (tini). Spring shutdown hooks finish flights first.

## Step 11 — SCAN `trivy image my-java-app:1`
EXPECT 0 HIGH/CRITICAL.

## Step 12 — CLEAN `docker stop my-java-app && docker rm my-java-app`
