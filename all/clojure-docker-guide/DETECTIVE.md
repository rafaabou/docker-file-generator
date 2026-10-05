# CLOJURE DOCKER DETECTIVE — 10 Steps (JVM family: read JAVA guide first)

## Step 1 — Build File (leiningen or tools.deps?)

```bash
ls project.clj deps.edn bb.edn 2>/dev/null
```

- `project.clj` → LEIN template. `deps.edn` → DEPS-EDN template.
- `bb.edn` alone → Babashka scripts (not a server — different game).

---

## Step 2 — Main Namespace (THE Clojure question — honest!)

```bash
grep -E ":main|:aot" project.clj deps.edn 2>/dev/null | head -4
```

- `:main my.app.core` → entry EXACT (like Scala mainClass!).
- MISSING → uberjar builds but CMD is unknown. SET `:main` + `:aot`
  first. No guessing (same honest rule as Scala!).

---

## Step 3 — Uberjar Name + Path

```bash
grep -E ":uberjar-name|:jar-name|:target-path" project.clj deps.edn 2>/dev/null | head -3; ls target/uberjar/ 2>/dev/null
```

- lein default: `target/uberjar/<app>-<ver>-standalone.jar`.
- tools.build: `target/<name>.jar` (alias decides!).
- What you use: EXACT COPY path — verify with a local build + `ls`
  (jar paths move between setups — never guess!).

---

## Step 4 — Port + Health

```bash
grep -rn ":port\|PORT\|3000\|8080\|health\|/ping\|defroutes\|defn app" src/ resources/ 2>/dev/null | head -8
```

- Ring/Jetty default: **3000** (NOT 8080!).
- Compojure/Reitit: health hand-mapped or skip. Jetty `Started` log = PEN.

---

## Step 5 — Settings (environ lib!)

```bash
grep -rn "env :\|environ\|System/getenv" src/ project.clj 2>/dev/null | head -8
```

- `environ.core/env` reads `DATABASE_URL`-style vars → `-e` flags.
- `config.edn`/`profiles.clj` layers < env (env always wins).

---

## Step 6 — Profiles (dev vs uberjar!)

```bash
grep -A 8 ":profiles" project.clj 2>/dev/null | head -12
```

- `:dev` profile deps (nrepl, test tools) must NOT leak into uberjar.
- lein includes only non-dev by default in uberjar — VERIFY with
  `jar tf` (no `nrepl` inside!).

---

## Step 7 — Memory (JVM trio)

- `JAVA_OPTS="-XX:MaxRAMPercentage=75.0"` — Clojure boots are HEAVY
  (seconds + RAM); without it, small boxes die at 137.

---

## Step 8 — AOT Reality Check (slow boot!)

```bash
grep -E ":aot" project.clj 2>/dev/null | head -2
```

- `:aot :all` (or `[my.app]`) = precompiled (fast boot, big jar).
- NO `:aot` = compiles at STARTUP (slow boot 30-60s+ → grace 60s!).
  Know which — it sets your HEALTHCHECK start-period!

---

## Step 9 — Tests

```bash
lein test 2>&1 | tail -3 || clojure -M:test 2>&1 | tail -3
```

- Green outside = versions proven. Never ships.

---

## Step 10 — SNAPSHOT Drift (Clojure classic!)

```bash
grep -E "SNAPSHOT" project.clj deps.edn 2>/dev/null | head -5
```

- `x.y.z-SNAPSHOT` deps CHANGE under you (nightly!). Release time =
  pin every SNAPSHOT to a release version. Reproducibility demands it.
