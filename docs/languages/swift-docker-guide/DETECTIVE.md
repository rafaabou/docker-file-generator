# SWIFT DOCKER DETECTIVE — 10 Steps for ANY Swift Application

## Step 1 — Package File (the card)

```bash
ls Package.swift
```

- `Package.swift` = card (targets, products, dependencies).
- `Package.resolved` = receipt (EXACT pins — commit it, COPY it!).

---

## Step 2 — Tools Version + Executable Target

```bash
grep -E "swift-tools-version" Package.swift | head -1; grep -B 2 -A 4 "executableTarget" Package.swift | head -20
```

- `swift-tools-version: 5.10` → builder `swift:5.10-amazonlinux2`.
- `.executableTarget(name: "MyApp")` → binary lands at
  `.build/release/MyApp`. The NAME is your COPY path + CMD.

---

## Step 3 — Resolved Pins (receipt check)

```bash
ls Package.resolved && grep -c "identity" Package.resolved
```

- Present with N identities → COPY it with the card (reproducible).
- Absent → deps float (first `swift build` writes it — commit the result!).

---

## Step 4 — Port Number

```bash
grep -rn "bind\|port\|PORT\|configure\|app.http" Sources/ 2>/dev/null | head -6
```

- Vapor: `app.http.server.configuration.port` (default **8080**).
- Hummingbird: `.serve(.http(host:port))` — same hunt.
- What you use: EXPOSE (PENCIL until the `Server starting` log line).

---

## Step 5 — Environment + Health

```bash
grep -rn "Environment.get\|ProcessInfo\|/health\|/ping" Sources/ 2>/dev/null | head -8
```

- `Environment.get("DATABASE_URL")` = settings → `-e` flags.
- Health is hand-mapped in Vapor (no actuator!) — else skip block.

---

## Step 6 — TLS Client? (NIO SSL)

```bash
grep -rn "NIOSSL\|https\|URLSession" Sources/ Package.swift 2>/dev/null | head -5
```

- Match → add TLS libs ONLY if NIOSSL/link proof demands it
  (runner is amazonlinux:2023 via yum, not apt).
- Pure-http app → no extra libs (smaller runner).

---

## Step 7 — System Libraries (apt in builder?)

```bash
grep -rn "systemLibrary\|pkgConfig\|brew " Package.swift README.md 2>/dev/null | head -5
```

- `systemLibrary` targets (e.g. C libraries) → builder needs the
  matching `libX-dev` package. Each one becomes an install line.

---

## Step 8 — Build Command (outside proof)

```bash
swift build -c release 2>&1 | tail -2
```

- Green outside = toolchain + pins proven. Binary appears at
  `.build/release/<NAME>` — VERIFY the exact path with `ls` now
  (never guess it in the Dockerfile!).

---

## Step 9 — Tests

```bash
swift test 2>&1 | tail -3
```

- Green = version proven. `.build/` never ships (debug artifacts!).

---

## Step 10 — Linux Gotcha (Foundation gaps!)

```bash
grep -rn "FoundationNetworking\|URLSession\|DateFormatter" Sources/ 2>/dev/null | head -5
```

- Code written on macOS may use Apple-only APIs that behave
  DIFFERENTLY (or fail) on Linux. `swift-corelibs-foundation` gaps
  are the #1 "works on Mac, dies in box" cause. Build+test on Linux
  (or in the builder image) BEFORE trusting macOS-green tests.
