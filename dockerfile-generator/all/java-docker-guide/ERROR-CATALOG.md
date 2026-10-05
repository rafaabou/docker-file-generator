# ERROR CATALOG — Java: Common Errors + Fixes

## BUILD ERRORS

### "Could not resolve dependencies / offline mode"
FIX: `dependency:go-offline` layer ran before sources existed — correct
order is pom/gradle files FIRST, then the offline step, then src.
PROOF: Dockerfile order matches template (manifests → offline → src).

### "invalid target release: 21" (or 17)
FIX: Builder JDK older than code. Match builder tag to Step 2
(`maven:3.9-eclipse-temurin-21` for Java 21 code).
PROOF: Step 2 grep vs builder FROM line.

### "Unable to find main class" / jar runs nothing
FIX: Thin jar shipped (plain `jar` task, not bootJar/shadowJar).
Gradle: need `bootJar`/`shadowJar` output; Maven: spring-boot repackage.
PROOF: `jar tf app.jar | grep -i "main\|BooT-INF"` — fat jar has BOOT-INF/.

### Quarkus "quarkus-run.jar not found"
FIX: Fast-jar layout: runner needs the WHOLE `quarkus-app/` dir, not
one jar. `COPY --from=builder /app/target/quarkus-app/ ./`
PROOF: Step 9 framework=quarkus → copy the directory.

## RUNTIME ERRORS

### Starts then OOMKilled (exit 137)
FIX: JVM ignored the box size. Set `JAVA_OPTS`
`-XX:MaxRAMPercentage=75.0` (Detective Step 8).
PROOF: `docker stats` vs `-Xmx` default (1/4 of HOST ram — too much).

### Health never green (actuator 404)
FIX: Actuator dep missing — `/actuator/health` doesn't exist without
`spring-boot-starter-actuator`. Add dep OR point HEALTHCHECK at a real
mapped path (Step 6).
PROOF: `curl localhost:8080/actuator/health` on host first.

### "connection refused" / slow start marked dead
FIX: Spring needs 20-60s to wake — `start-period=30s` minimum,
60s for big apps. Don't let the 2nd knock kill a booting app.
PROOF: logs show `Started Application` AFTER failed knocks.

### Port already bound / wrong port
FIX: `server.port` (Step 5) vs `-p` vs EXPOSE must agree three ways.
PROOF: log line `Tomcat started on port(s): N` is the PEN.
