# JAVA DOCKER DETECTIVE — 10 Steps for ANY Java Application

## Step 1 — Build Tool (Maven or Gradle)

```bash
ls pom.xml build.gradle build.gradle.kts mvnw gradlew 2>/dev/null
```

- `pom.xml` (+ `mvnw` = use the wrapper, pins Maven) → Maven path.
- `build.gradle(.kts)` (+ `gradlew`) → Gradle path.
- What you use: builder image + build command (Steps 3-4).

---

## Step 2 — Java Version

```bash
grep -E "maven.compiler|sourceCompatibility|targetCompatibility|jvmTarget|JavaVersion" pom.xml build.gradle* 2>/dev/null | head -3; grep -A 2 '"engines"' package.json 2>/dev/null; ls .java-version 2>/dev/null
```

- What you see: `17`, `21`, `11` ...
- What you use: runner `eclipse-temurin:<N>-jre-alpine`
  (21 = safe LTS default when nothing pinned).

---

## Step 3 — Wrapper (reproducibility)

```bash
ls mvnw gradlew 2>/dev/null
```

- Present → build WITH it (`./mvnw`, `./gradlew`) — pins the tool.
- Absent → builder image provides it (`maven:3.9-...`).

---

## Step 4 — Jar Path (what gets built)

```bash
grep -E "finalName|<artifactId>" pom.xml | head -3; grep -E "archivesBaseName|applicationName" build.gradle* 2>/dev/null | head -3
```

- Maven → `target/<artifact>-<version>.jar` (Spring: executable).
- Gradle → `build/libs/*.jar` (bootJar/shadowJar = fat, runnable).
- What you use: the `COPY --from=builder .../*.jar app.jar` line.
  Thin jar + lib/ folder? Copy both, adjust `-cp`.

---

## Step 5 — Port Number

```bash
grep -rn "server.port\|SERVER_PORT\|setPort\|port =" --include="*.properties" --include="*.yml" --include="*.yaml" --include="*.java" --include="*.kt" . 2>/dev/null | grep -v test | head -5
```

- Spring default: **8080** (`server.port` overrides).
- What you use: `EXPOSE 8080` (PENCIL until the `Tomcat started`
  / `Netty started` log line).

---

## Step 6 — Health Endpoint

```bash
grep -rn "actuator/health\|/health\|/ping" --include="*.properties" --include="*.yml" --include="*.java" . 2>/dev/null | head -5
```

- Spring Actuator → `/actuator/health` (needs the actuator dep!).
- Plain → `/health` if mapped, else skip HEALTHCHECK.

---

## Step 7 — Environment / Config

```bash
grep -rhoP '\$\{[A-Z_]+\}|System\.getenv\("\w+"\)|environment\("\w+"\)' --include="*.properties" --include="*.yml" --include="*.java" --include="*.kt" . 2>/dev/null | sort -u | head -15
```

- Spring `${VAR:default}` = optional with backup; bare = required.
- What you use: `-e` flags; `SPRING_PROFILES_ACTIVE` picks the config.

---

## Step 8 — Memory (boxes are small!)

```bash
grep -rn "Xmx\|MaxRAMPercentage" Dockerfile* *.md 2>/dev/null | head -3
```

- JVM defaults assume BIG machines — in a 512MB box it dies.
- What you use: `ENV JAVA_OPTS="-XX:MaxRAMPercentage=75.0"`
  (percentage, not fixed MB — scales with `--memory` flag).

---

## Step 9 — Framework

```bash
grep -E "spring-boot|quarkus|micronaut|ktor|javalin" pom.xml build.gradle* 2>/dev/null | head -5
```

- Spring Boot → executable jar, 8080, actuator health.
- Quarkus → `quarkus-app/quarkus-run.jar` (fast-jar layout!).
- Micronaut → shadowJar `*-all.jar`.
- Ktor/plain → `application.conf` port (default 8080).

---

## Step 10 — Tests

```bash
./mvnw -B test 2>&1 | tail -3 || ./gradlew test 2>&1 | tail -3
```

- Green on host = toolchain proven. CI runs tests; the image
  ships `package -DskipTests` output (tests already passed).
