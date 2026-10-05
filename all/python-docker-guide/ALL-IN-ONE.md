# PYTHON DOCKER GUIDE — ALL IN ONE
# Production-Grade Dockerfiles for ANY Python Application
# FastAPI / Flask / Django — From First Principles to Production

---

# PART 1: RECONNAISSANCE — 4 Steps for ANY Python Application

Run these in ANY Python application folder to discover framework, web server, module name, and port.

## Step 1 — Application Type (FastAPI / Flask / Django?)

```bash
grep -rn "FastAPI\|Flask\|Django" --include="*.py" . | head -5
```

- `FastAPI(...)` found = application type FASTAPI, web server = `uvicorn`
- `Flask(...)` found = application type FLASK, web server = `gunicorn`
- `Django` found = application type DJANGO, web server = `gunicorn`
- NOTHING found = not a Python web application, stop here

## Step 2 — Web Server Package (requirements.txt)

```bash
grep -n "uvicorn\|gunicorn\|ddtrace\|flask\|fastapi\|django" requirements.txt
```

- Confirms web server package exists in dependency list
- `ddtrace` present = APM tracer available (production keeps, development drops)

## Step 3 — Module + Application Object (module:app name)

```bash
ls *.py
grep -n "= FastAPI\|= Flask" *.py
```

- Module file name minus `.py` = first part (`main.py` -> `main`)
- Left side of `=` = second part (`app = FastAPI` -> `app`)
- Join with `:` = `main:app` (FASTAPI/FLASK)
- Django: `grep "wsgi\|asgi" *.py` -> `wsgi:application` or `asgi:application`

## Step 4 — Port Number

```bash
grep -rn "5001\|5000\|8000\|8080\|3000\|PORT" --include="*.py" --include="*.http" --include="*.md" --include="Dockerfile" . | head -10
curl -s localhost:YOUR_PORT/health
```

- Port number NEVER lives in `main.py` for FastAPI/Flask (this is normal!)
- Lives in Dockerfile, test files, README, docker-compose.yml
- If NOTHING found = YOU choose: FastAPI `8000`, Flask `5000`, Django `8000`
- Must use SAME number in: `EXPOSE` + `--port` + `-p` at runtime

## Production Rules (no reconnaissance needed)

- `0.0.0.0` = bind all interfaces (Docker ALWAYS, never `127.0.0.1` in container)
- `127.0.0.1` = bind localhost only (local PC OK, Docker BROKEN)
- `EXPOSE` = documentation only, does NOT publish port (port publishing = `-p` at runtime)
- `.dockerignore` = minimal image (secrets `.env` NEVER in image, pass `-e` at runtime)
- `tests/` = KEEP in git (test suite memory), OUT of container (test suite runs outside + CI)
- `--no-cache-dir` = no pip cache in image, minimal size
- `["..."]` exec form = direct process, clean signal handling (never string form in production)

---

# PART 2: FASTAPI Dockerfile Template

```dockerfile
# STAGE 1: builder (deps installed here, toolchain stays behind)
FROM python:3.12.4-alpine AS builder
WORKDIR /app
ARG APP_VERSION=0.1.0
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# STAGE 2: runtime (knock tool + guard; deps carried over)
FROM python:3.12.4-alpine
RUN apk add --no-cache tini wget
WORKDIR /app
COPY --from=builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY . .
EXPOSE 5001
ENV APP_VERSION=$APP_VERSION
RUN addgroup -S app && adduser -S app -G app
USER app
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD wget -qO- http://localhost:5001/health || exit 1
ENTRYPOINT ["/sbin/tini", "--"]
CMD ["ddtrace-run", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "5001"]
```

- `FROM python:3.12.4-alpine` = pinned minimal base image
- `WORKDIR /app` = application root inside container
- `ARG APP_VERSION=0.1.0` = build-time variable (answers `main.py:9` default)
- `COPY requirements.txt .` = Layer 1: dependencies only (Docker cache)
- `RUN pip install --no-cache-dir -r requirements.txt` = install + no cache bloat
- `COPY . .` = Layer 2: source code (cached after deps)
- `EXPOSE 5001` = port documentation (must match `--port`)
- `ENV APP_VERSION=$APP_VERSION` = runtime variable (version shows in `/health`)
- `RUN addgroup/adduser + USER app` = non-root security (never root in production)
- `HEALTHCHECK` = container self-diagnosis (K8s liveness probe)
- `CMD` = application server + APM tracer, exec form for clean signals

Fill from reconnaissance: `YOUR_PORT` = Step 4, `YOUR_FILE:app` = Step 3

---

# PART 3: FLASK Dockerfile Template

```dockerfile
FROM python:3.12.4-alpine
WORKDIR /app
ARG APP_VERSION=1.0.0
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 5000
ENV APP_VERSION=$APP_VERSION
RUN addgroup -S app && adduser -S app -G app
USER app
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD wget -qO- http://localhost:5000/health || exit 1
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "4", "--timeout", "120", "--preload", "app:app"]
```

Key differences from FastAPI:
- Web server = `gunicorn` (NOT `uvicorn`)
- `--bind 0.0.0.0:5000` (gunicorn style, not `--host`+`--port`)
- `--workers 4` (CPU*2+1, Flask is sync, needs workers)
- `--preload` (load application once, share memory, production best practice)
- No `collectstatic` needed (Flask has no static collector)

Fill from reconnaissance: `YOUR_PORT` = Step 4 (default 5000), `YOUR_FILE:app` = Step 3 (e.g. `app:app`)

---

# PART 4: DJANGO Dockerfile Template

```dockerfile
FROM python:3.12.4-alpine
WORKDIR /app
ARG APP_VERSION=1.0.0
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN python manage.py collectstatic --noinput
EXPOSE 8000
ENV APP_VERSION=$APP_VERSION
RUN addgroup -S app && adduser -S app -G app
USER app
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD wget -qO- http://localhost:8000/health || exit 1
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "4", "--timeout", "120", "project.wsgi:application"]
```

Key differences from FastAPI/Flask:
- `collectstatic` line = Django compiles CSS/JS/images for nginx (FastAPI/Flask don't need this)
- `wsgi:application` (NOT `app:app`) = Django uses WSGI interface
- Optional extras: `RUN python manage.py migrate --noinput` (creates DB tables)

Fill from reconnaissance: `YOUR_PORT` = Step 4 (default 8000), `project.wsgi` = Step 3 grep "wsgi"

---

# PART 5: DOCKERIGNORE Template (for ALL Python applications)

```
# Artifacts to Exclude (never in container)
.git
.venv
venv
env/
__pycache__
*.pyc
*.pyo
.pytest_cache
.ruff_cache
.mypy_cache
.coverage
htmlcov/
coverage.xml
*.log

# Secrets (NEVER bake into image, pass -e at runtime)
.env
.env.*
environment.sh

# Unnecessary Files (application server does not read at runtime)
README.md
README.rst
CHANGELOG.md
LICENSE
tests/
test-ai-service.http
*.test.py
Dockerfile
.dockerignore
.gitignore
.gitlab-ci.yml
.github/
.vscode/
.idea/
*.md

# Build Artifacts
dist/
build/
*.egg-info/
*.egg
target/
```

- Secrets `.env` NEVER in image (pass `-e` at runtime)
- `tests/` OUT of container (test suite runs on host + CI)
- `README.md` OUT of container (application server does not read it)
- `Dockerfile` OUT of container (build recipe, not runtime file)

---

# PART 6: VERIFY CHECKLIST — 12 Steps (Production-Grade)

After building YOUR Dockerfile, run each step 1 by 1. If ANY step fails, fix before moving to next.

## Step 1 — BUILD

```bash
docker build -t my-app:1 .
```

EXPECT: green, no errors
ERROR "no such file" -> forgot dot at end
ERROR "no requirements.txt" -> wrong folder, cd to app folder first

## Step 2 — RUN

```bash
docker run -d -p 5001:5001 --name my-app my-app:1
```

EXPECT: container starts, no crash
ERROR "port already in use" -> another container uses same port: `docker stop my-app`

## Step 3 — HEALTH

```bash
curl -s localhost:5001/health
```

EXPECT: `{"status":"ok", "version":"...", "capabilities":[...]}`
ERROR "connection refused" -> wrong port, check `-p` matches `EXPOSE`
ERROR "main not found" -> `COPY . .` missed source file

## Step 4 — TESTS OUTSIDE

```bash
pytest tests -q
```

EXPECT: ALL TESTS OK (e.g. "19 passed")
This confirms test suite runs outside container = minimal image correct

## Step 5 — PROOF MINIMAL

```bash
docker run --rm my-app:1 ls -a /app
```

EXPECT: `main.py`, `routers/`, `requirements.txt`, `.env.example` only
BAD: `README.md`, `tests/`, `Dockerfile` visible -> `.dockerignore` missing
BAD: `.env` visible -> SECRETS EXPOSED! Fix `.dockerignore` immediately

## Step 6 — LAYERS

```bash
docker history my-app:1
```

EXPECT: layers visible, dependencies installed before source code
If dependencies layer is huge -> forgot `--no-cache-dir` (pip cache bloat)

## Step 7 — NON-ROOT CHECK

```bash
docker exec my-app id
```

EXPECT: `uid=1000(app)` or similar non-root user
BAD: `uid=0(root)` -> missing `USER` directive (security risk)

## Step 8 — READ-ONLY CHECK

```bash
docker inspect my-app:1 | grep -i "readonly\|ReadonlyRootfs"
```

EXPECT: true (if `--read-only` was used at runtime)

## Step 9 — VULNERABILITY SCAN

```bash
trivy image my-app:1
```

EXPECT: 0 HIGH/CRITICAL vulnerabilities
BAD: vulnerabilities found -> update base image or dependencies, rebuild

## Step 10 — NETWORK + VOLUME CHECK

```bash
docker inspect my-app:1 | grep -A 5 "Networks"
docker inspect my-app:1 | grep -A 5 "Mounts"
```

EXPECT: default bridge, no bind mounts (stateless)

## Step 11 — LOGS

```bash
docker logs my-app:1
```

EXPECT: uvicorn/gunicorn started message, no errors

## Step 12 — CLEAN

```bash
docker stop my-app && docker rm my-app
```

Use `--rm` flag for automatic cleanup: `docker run --rm ...`

---

# PART 7: ERROR CATALOG — Common Errors + Fixes

## BUILD ERRORS (docker build)

### "no such file: Dockerfile"
FIX: Wrong directory. `cd` to application folder first.

### "no requirements.txt"
FIX: `COPY requirements.txt .` has wrong path, verify file exists.

### "COPY failed: file not found"
FIX: File names wrong or directory missing (case-sensitive on Linux).

### "No module named fastapi" or "No module named flask"
FIX: requirements.txt missing that package OR `RUN pip install` line incorrect.

## RUNTIME ERRORS (docker run / curl)

### "connection refused" on curl localhost:5001
FIX 1: Wrong port, verify `-p` matches `EXPOSE` + `CMD --port`
FIX 2: Container crashed, check: `docker logs my-app`
FIX 3: `127.0.0.1` binding, use `0.0.0.0` in CMD

### "main:app not found"
FIX 1: `COPY . .` missed source file (forgot second COPY layer)
FIX 2: Wrong `file:app` name (`ls *.py` + `grep "= FastAPI"`)
FIX 3: WORKDIR wrong, files not on `/app`

### "address already in use"
FIX: Another container uses same port. Stop it: `docker stop OLD-NAME`

### "No module named uvicorn" inside container
FIX: requirements.txt missing uvicorn OR `RUN pip install` line incorrect.

### curl returns empty or 404
FIX: Application started but `/health` endpoint missing.
FIX: Application crashed mid-start: `docker logs my-app`

## SECURITY ERRORS

### .env leaked in container
FIX: Add `.env` to `.dockerignore`
URGENT: Rotate keys immediately if ever committed to version control

## CACHE ERRORS

### Rebuilds install pip every time
FIX: COPY order incorrect (dependencies must be BEFORE source code)
RULE: `COPY requirements.txt .` -> `RUN pip install` -> `COPY . .` (Docker layer cache)

---

# PART 8: SECURITY BEST PRACTICES — DevSecOps Production Hardening

## 8.1 Non-Root User (CRITICAL)

Never run containers as root. Add to EVERY Dockerfile:

```dockerfile
RUN addgroup -S app && adduser -S app -G app
USER app
```

- Before CMD, after source code copy
- Files copied before USER are owned by root (use `COPY --chown app:app` if needed)
- Verify: `docker exec my-app id` -> must show `uid=1000(app)`

## 8.2 HEALTHCHECK Instruction

Container self-diagnosis for orchestrators (K8s liveness/readiness probes):

```dockerfile
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD wget -qO- http://localhost:PORT/health || exit 1
```

- `--interval=30s` = check every 30 seconds
- `--timeout=5s` = fail if no response in 5 seconds
- `--start-period=10s` = grace period for startup
- `--retries=3` = mark unhealthy after 3 consecutive failures
- Requires `/health` endpoint in application (FastAPI/Flask/Django all support this)

## 8.3 Read-Only Filesystem

Prevent runtime writes to container filesystem:

```bash
docker run --read-only --tmpfs /tmp:rw,noexec,nosuid --tmpfs /var/run my-app:1
```

- `--read-only` = container filesystem is immutable
- `--tmpfs /tmp` = writable tmpfs for temporary files (no persistence)
- Application must write logs to stdout/stderr, not files

## 8.4 Drop Capabilities

Minimize Linux capabilities:

```bash
docker run --cap-drop ALL --cap-add NET_BIND_SERVICE --security-opt no-new-privileges my-app:1
```

- `--cap-drop ALL` = remove all capabilities, then add back only what's needed
- `--cap-add NET_BIND_SERVICE` = only if binding to ports < 1024
- `--security-opt no-new-privileges` = prevent privilege escalation

## 8.5 Image Vulnerability Scanning

Scan images before deployment:

```bash
# Trivy (recommended, free, fast)
trivy image my-app:1

# Docker Scout (built into Docker Desktop)
docker scout cves my-app:1

# Grype (alternative)
grype my-app:1
```

- CI/CD gate: fail pipeline if HIGH/CRITICAL CVEs found
- Scan base image + dependencies + application code
- Regular rescan (new CVEs discovered daily)

## 8.6 Multi-Stage Builds (Advanced)

Separate build stage from runtime stage to reduce attack surface:

```dockerfile
# Stage 1: Build
FROM python:3.12.4-alpine AS builder
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN python -m py_compile main.py

# Stage 2: Runtime (minimal)
FROM python:3.12.4-alpine
WORKDIR /app
COPY --from=builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=builder /app/main.py .
COPY --from=builder /app/routers ./routers
RUN addgroup -S app && adduser -S app -G app
USER app
EXPOSE 5001
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "5001"]
```

- Stage 1: full Python + pip + source code (build tools)
- Stage 2: minimal Python + installed packages + compiled code only
- Result: 60-80% smaller image, no build tools in production

## 8.7 Secrets Management

NEVER bake secrets into images:

```bash
# WRONG (secrets in image)
ENV GEMINI_API_KEY=sk-abc123

# CORRECT (secrets at runtime)
docker run -e GEMINI_API_KEY=sk-abc123 my-app:1

# PRODUCTION (external secrets)
# Docker Secrets (Swarm)
# Kubernetes Secrets + Vault
# AWS Secrets Manager / GCP Secret Manager
```

- `.dockerignore` excludes `.env` files
- `-e` flag passes secrets at runtime
- Production: use external secrets manager (HashiCorp Vault, K8s Secrets)

## 8.8 Security Verification Checklist

```bash
# 1. Non-root user
docker exec my-app id
# EXPECT: uid=1000(app)

# 2. No capabilities
docker inspect my-app:1 | grep CapDrop
# EXPECT: ALL

# 3. Read-only filesystem
docker inspect my-app:1 | grep ReadOnly
# EXPECT: true

# 4. No secrets in image
docker run --rm my-app:1 env | grep -i "key\|secret\|token"
# EXPECT: empty (no secrets visible)

# 5. Vulnerability scan
trivy image my-app:1
# EXPECT: 0 HIGH/CRITICAL

# 6. No new privileges
docker inspect my-app:1 | grep SecurityOpt
# EXPECT: no-new-privileges:true
```

---

# QUICK REFERENCE — All 3 Frameworks Comparison

| Feature | FastAPI | Flask | Django |
|---|---|---|---|
| Base Image | `python:3.12.4-alpine` | `python:3.12.4-alpine` | `python:3.12.4-alpine` |
| Application | `main.py` + `app = FastAPI()` | `app.py` + `app = Flask(__name__)` | `manage.py` + `wsgi.py` + `application` |
| Web Server | `uvicorn` (async, single worker OK) | `gunicorn` (sync, needs `--workers`) | `gunicorn` (sync, needs `--workers`) |
| Dependencies | `requirements.txt` | `requirements.txt` | `requirements.txt` |
| Port | `5001` or `8000` (YOU choose) | `5000` | `8000` |
| CMD | `uvicorn file:app` | `gunicorn file:app` | `gunicorn wsgi:application` |
| Host Binding | `0.0.0.0` always in container | Same | Same |
| Extra | None | None | `collectstatic --noinput` |
| Ignore | Same template | Same | Same |
| Tests | `pytest tests -q` outside | Same | Same |
| Security | USER app + HEALTHCHECK | Same | Same |

---

**Remember: Reconnaissance First, Then Build, Then Verify!**
**Production-Grade Always. From First Principles. Professional Hardening.**
