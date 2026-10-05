# VERIFY CHECKLIST — 12 Steps (Production-Grade)

After building YOUR Dockerfile, run each step 1 by 1. If ANY step fails, fix before moving to next.

## Step 1 — BUILD

```bash
docker build -t my-go-app:1 .
```

EXPECT: green, no errors
ERROR "no such file" -> forgot dot at end
ERROR "no go.mod" -> wrong folder, cd to app folder first

## Step 2 — RUN

```bash
docker run -d -p 3001:3001 --name my-go-app my-go-app:1
```

EXPECT: container starts, no crash
ERROR "port already in use" -> another container uses same port: `docker stop my-go-app`

## Step 3 — HEALTH

```bash
curl -s localhost:3001/health
```

EXPECT: `{"status":"ok","version":"..."}`
ERROR "connection refused" -> wrong port, check `-p` matches `EXPOSE`
ERROR "main not found" -> binary name wrong in CMD

## Step 4 — TESTS OUTSIDE

```bash
go test ./...
```

EXPECT: all tests pass
This confirms test suite runs outside container = minimal image correct

## Step 5 — PROOF MINIMAL

```bash
docker run --rm my-go-app:1 ls -la /
```

EXPECT: only `main` binary, no source code, no go.mod
BAD: source files visible -> .dockerignore missing

## Step 6 — LAYERS

```bash
docker history my-go-app:1
```

EXPECT: layers visible, binary is small (~5-10MB)
If binary is huge -> forgot `CGO_ENABLED=0` or has debug symbols

## Step 7 — NON-ROOT CHECK

```bash
docker exec my-go-app id
```

EXPECT: `uid=1000(app)` or similar non-root user
BAD: `uid=0(root)` -> missing `USER` directive (security risk)

## Step 8 — READ-ONLY CHECK

```bash
docker inspect my-go-app:1 | grep -i "readonly"
```

EXPECT: true (if `--read-only` was used at runtime)

## Step 9 — VULNERABILITY SCAN

```bash
trivy image my-go-app:1
```

EXPECT: 0 HIGH/CRITICAL vulnerabilities
BAD: vulnerabilities found -> update base image or dependencies, rebuild

## Step 10 — NETWORK + VOLUME CHECK

```bash
docker inspect my-go-app:1 | grep -A 5 "Networks"
docker inspect my-go-app:1 | grep -A 5 "Mounts"
```

EXPECT: default bridge, no bind mounts (stateless)

## Step 11 — LOGS

```bash
docker logs my-go-app
```

EXPECT: application started message, no errors

## Step 12 — CLEAN

```bash
docker stop my-go-app && docker rm my-go-app
```

Use `--rm` flag for automatic cleanup: `docker run --rm ...`
