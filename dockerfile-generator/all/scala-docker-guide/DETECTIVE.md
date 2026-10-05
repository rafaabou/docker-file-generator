# SCALA DOCKER DETECTIVE — 10 Steps (JVM family: read JAVA guide first)

## Step 1 — Build File

```bash
ls build.sbt build.sc 2>/dev/null; cat project/build.properties 2>/dev/null
```

- `build.sbt` + `project/build.properties` (`sbt.version=1.9.x`)
  pins the tool. sbt is the norm for Scala.

---

## Step 2 — mainClass (THE Scala question — honest!)

```bash
grep -rn "mainClass\|Compile.*main" build.sbt project/ 2>/dev/null | head -5
```

- `Compile / mainClass := Some("com.example.Main")` → CMD known, EXACT.
- MISSING → STOP. Set it first. The honest generator writes a TODO
  CMD + WARNs rather than guessing. No guessing here either!

---

## Step 3 — Scala + JDK Era

```bash
grep -E "scalaVersion" build.sbt | head -2; grep -E "sourceCompatibility|toolchain|languageVersion" build.sbt project/ 2>/dev/null | head -3
```

- `scalaVersion := "2.13.x"` / `"3.x"` → JDK 17 runner fine.
- `2.12.x` or older → JDK 8/11 era runner (old bytecode!).
- What you use: runner `eclipse-temurin:11-jre-alpine` FROZEN (override via SBT_IMAGE=).

---

## Step 4 — Fat Jar Task (three flows, generator picks by card)

```bash
grep -E "PlayScala|PlayJava|JavaAppPackaging|sbt-native-packager|mainClass" build.sbt project/*.sbt project/*.scala 2>/dev/null | head -6
```

- Play (`PlayScala|PlayJava`) → `RUN sbt dist` (zip → unzip → `/app/bin/<name>`).
- `JavaAppPackaging`/`sbt-native-packager` → `RUN sbt stage` (`/app/stage/bin/<name>`).
- Plain → `RUN sbt package` (thin jar + `mainClass` → `java -cp /app/* <Main>`).
- No mainClass anywhere → honest TODO in CMD (never invent one).

---

## Step 5 — Port + Health

```bash
grep -rn "port\|PORT\|9000\|8080\|/health\|/ping" src/main/ conf/ 2>/dev/null | head -6
```

- Play: **9000** (`play.server.http.port`), NOT 8080!
- Akka-HTTP/http4s: port in code (PEN hunt).
- NO actuator anywhere in Scala → health hand-mapped or skip.
- Akka remoting? SECOND port (25520 artery!) — catch ALL binds!

---

## Step 6 — Secrets (Play key!)

```bash
grep -rn "play.http.secret\|application.secret" conf/ src/ 2>/dev/null | head -3
```

- `play.http.secret.key` via `-e` (same family as Rails master key!).
- NEVER baked, NEVER default `"changeme"` in production.

---

## Step 7 — Memory (JVM trio)

```bash
grep -rn "Xmx\|MaxRAM" *.md Dockerfile* 2>/dev/null | head -3
```

- `JAVA_OPTS="-XX:MaxRAMPercentage=75.0"` — all JVMs ignore boxes
  without it (exit 137 OOMKilled).

---

## Step 8 — Framework

```bash
grep -E "play|akka-http|http4s|zio-http|tapir" build.sbt 2>/dev/null | head -5
```

- play → PLAY template (9000). akka-http/http4s/zio → PLAIN-SBT
  template (in-code port + YOUR_MAIN_CLASS CMD).

---

## Step 9 — Tests

```bash
sbt test 2>&1 | tail -3
```

- Green outside = versions proven. Never ships.

---

## Step 10 — Version Catalog Drift (sbt 1.9+)

```bash
grep -E "versionScheme|dependencyOverrides" build.sbt 2>/dev/null | head -3
```

- `versionScheme := "early-semver"` mismatches = eviction warnings.
  Resolve on host (`sbt evicted`) BEFORE building the box.
