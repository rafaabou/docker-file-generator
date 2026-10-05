# VERIFY CHECKLIST — Node.js (12 Steps, Production-Grade)

After building YOUR Dockerfile, run each step 1 by 1. If ANY step fails, fix before moving to next.

## Step 1 — BUILD

```bash
docker build -t my-node-app:1 .
```

EXPECT: green, no errors
ERROR lockfile sync -> `npm install` on host, rebuild
ERROR gyp/build -> add python3 make g++ to builder (Detective Step 8)

## Step 2 — RUN

```bash
docker run -d -p 3000:3000 --name my-node-app my-node-app:1
```

EXPECT: container stays up (`docker ps` shows it, not `Exited`)
ERROR instant exit -> CMD trap (bare `node` on a plugin file) — see ERROR-CATALOG

## Step 3 — HEALTH

```bash
curl -s localhost:3000/health
```

EXPECT: `{"status":"ok",...}`
ERROR "connection refused" -> `-p` vs EXPOSE mismatch, or app bound to 127.0.0.1

## Step 4 — LOGS (the pencil-to-pen proof)

```bash
docker logs my-node-app
```

EXPECT: `Server listening at http://...:3000` — the port is now PEN
ERROR nothing -> CMD ran a define-only file (same trap as Step 2)

## Step 5 — TESTS OUTSIDE

```bash
npm test
```

EXPECT: all pass — proves your Node version choice (Detective Step 3)

## Step 6 — PROOF NO DEV TOOLBOX

```bash
docker run --rm my-node-app:1 ls /app/node_modules/.bin | grep -E "tap|jest|vitest|mocha" || echo CLEAN
```

EXPECT: `CLEAN` (`--omit=dev` worked)
BAD: test runners listed -> install line wrong

## Step 7 — NON-ROOT CHECK

```bash
docker exec my-node-app id
```

EXPECT: `uid=... (app)`, never `uid=0(root)`

## Step 8 — LAYERS / SIZE

```bash
docker history my-node-app:1
```

EXPECT: node_modules layer cached; image ~200-300MB (alpine)
BAD: huge image -> build tools left in runtime, or single-stage with devDeps

## Step 9 — STOP IS POLITE

```bash
time docker stop my-node-app
```

EXPECT: stops in ~1-2s (tini forwarded SIGTERM)
BAD: 10s hang -> ENTRYPOINT/tini missing (then SIGKILL, rude)

## Step 10 — ENV COMPLETENESS

```bash
docker run --rm my-node-app:1 node -e "console.log('boot ok')"
```

Counter-check: compare Detective Step 7 env list against your `-e` flags.
Missing required var -> loud crash on real start (fix with `--env-file`).

## Step 11 — VULNERABILITY SCAN

```bash
trivy image my-node-app:1
```

EXPECT: 0 HIGH/CRITICAL (if any: update base image tag, rebuild)

## Step 12 — CLEAN

```bash
docker stop my-node-app && docker rm my-node-app
```

Use `--rm` flag for automatic cleanup: `docker run --rm ...`
