# KOTLIN DOCKER DETECTIVE — 10 Steps (JVM family: read JAVA guide first)

Kotlin compiles to JVM bytecode — 80% of this guide IS the java guide
(builder→jar→temurin JRE). Below: only the Kotlin differences.

## Step 1 — Build file (Gradle, almost always)

```bash
ls build.gradle.kts build.gradle pom.xml 2>/dev/null
```

- `.kts` (Kotlin script) is the norm; `pom.xml` possible (kotlin-maven-plugin).
- Same wrapper rule: `gradlew` present → use it.

---

## Step 2 — Kotlin + JVM versions

```bash
grep -E "kotlin\(|jvmTarget|sourceCompatibility|languageVersion" build.gradle.kts build.gradle pom.xml 2>/dev/null | head -5
```

- `jvmTarget = "17"` → runner temurin-17 JRE (same as Java Step 2).

---

## Step 3 — Fat jar task (THE Kotlin question)

```bash
grep -E "shadowJar|bootJar|application" build.gradle.kts build.gradle 2>/dev/null | head -5
```

- `shadowJar` → `build/libs/*-all.jar` (plain/Ktor apps).
- Spring Boot → `bootJar` (same as Java).
- What you use: exact fat-jar path in COPY (thin jar = dead box).

---

## Step 4 — Port

```bash
grep -rn "port\|PORT" --include="*.kt" --include="*.conf" --include="*.yaml" src/ 2>/dev/null | head -5
```

- Ktor: `application.conf` (`ktor.deployment.port`, default 8080).
- Spring: `server.port` (default 8080). Same PEN rule (log line).

---

## Step 5 — Health

```bash
grep -rn "health\|/ping\|StatusPages" --include="*.kt" src/ 2>/dev/null | head -5
```

- Ktor has NO actuator — health is hand-mapped or skipped.

---

## Steps 6-10 — Same as Java guide

Settings (`env::var`≈`System.getenv`), JAVA_OPTS memory, framework
(spring/ktor), tests (`./gradlew test`). See java-docker-guide.
