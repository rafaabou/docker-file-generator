# PYTHON DOCKER ERROR CATALOG — Common Errors + Fixes
# When the build or runtime fails, check here first. Fix 1 error at a time.

# === BUILD ERRORS (docker build) ===

## ERROR: "no such file: Dockerfile"
FIX: Wrong directory. `cd` to application folder first.
PROOF: `ls` should show Dockerfile + main.py + requirements.txt

## ERROR: "no requirements.txt"
FIX: `COPY requirements.txt .` has wrong path, verify file exists.
PROOF: `ls requirements.txt` in application folder

## ERROR: "COPY failed: file not found"
FIX: File names wrong or directory missing (case-sensitive on Linux).
PROOF: `ls -la` to see exact names

## ERROR: "No module named fastapi" or "No module named flask"
FIX: requirements.txt missing that package OR `RUN pip install` line incorrect.
PROOF: `grep -n "fastapi" requirements.txt` (must exist)

# === RUNTIME ERRORS (docker run / curl) ===

## ERROR: "connection refused" on curl localhost:5001
FIX 1: Wrong port, verify `-p` matches `EXPOSE` + `CMD --port`
FIX 2: Container crashed, check: `docker logs my-app`
FIX 3: `127.0.0.1` binding, use `0.0.0.0` in CMD

## ERROR: "main:app not found" or "module not found: main"
FIX 1: `COPY . .` missed application source (forgot second COPY layer)
FIX 2: Wrong `file:app` name (`ls *.py` + `grep "= FastAPI"`)
FIX 3: WORKDIR wrong, files not on `/app`

## ERROR: "address already in use" or "port already allocated"
FIX: Another container uses same port. Stop it: `docker stop OLD-NAME`
PROOF: `docker ps` shows old container on same port

## ERROR: "No module named uvicorn" (inside container)
FIX: requirements.txt missing uvicorn OR `RUN pip install` line incorrect.
PROOF: `grep -n "uvicorn" requirements.txt` (must exist)

## ERROR: curl returns empty or 404
FIX: Application started but `/health` endpoint missing (not all apps implement it).
FIX: Application crashed mid-start, check: `docker logs my-app`

# === SECURITY ERRORS (.env leaked) ===

## ERROR: docker run --rm my-app ls /app shows .env
FIX: `.env` in container = SECRETS EXPOSED! Add `.env` to `.dockerignore`
FIX: Rotate keys immediately if ever committed to version control

# === CACHE ERRORS (slow rebuild) ===

## ERROR: Rebuilds install pip every time (slow)
FIX: requirements.txt changed OR COPY order incorrect (dependencies must be BEFORE source code)
RULE: `COPY requirements.txt .` -> `RUN pip install` -> `COPY . .` (Docker layer cache)
