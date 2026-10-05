# PYTHON DOCKER VERIFY CHECKLIST — 12 Steps (Production-Grade)
# After building YOUR Dockerfile, run each step 1 by 1
# If ANY step fails, fix before moving to next

# Step 1 — BUILD (don't forget the dot!)
docker build -t my-app:1 .
# EXPECT: green, no errors
# ERROR "no such file" -> forgot dot at end
# ERROR "no requirements.txt" -> wrong folder, cd to app folder first

# Step 2 — RUN (publish port to host)
docker run -d -p 5001:5001 --name my-app my-app:1
# EXPECT: container starts, no crash
# ERROR "port already in use" -> another container uses same port, stop it: docker stop my-app

# Step 3 — HEALTH (probe the endpoint)
curl -s localhost:5001/health
# EXPECT: {"status":"ok", "version":"...", "capabilities":[...]}
# ERROR "connection refused" -> wrong port, check -p matches EXPOSE
# ERROR "main not found" -> COPY . . missed source file, check Dockerfile

# Step 4 — TESTS OUTSIDE (test suite on host, not in container)
pytest tests -q
# EXPECT: ALL TESTS OK (e.g. "19 passed")
# ERROR "no module" -> pip install pytest on host
# This confirms test suite runs outside container = minimal image correct

# Step 5 — PROOF MINIMAL (no unnecessary files inside)
docker run --rm my-app:1 ls -a /app
# EXPECT: main.py, routers/, requirements.txt, .env.example (source files only)
# BAD: README.md, tests/, Dockerfile visible -> .dockerignore missing or wrong
# BAD: .env visible -> SECRETS EXPOSED! Fix .dockerignore immediately

# Step 6 — LAYERS (inspect what was built)
docker history my-app:1
# EXPECT: layers visible, dependencies installed before source code
# If dependencies layer is huge -> forgot --no-cache-dir (pip cache bloat)

# Step 7 — NON-ROOT CHECK (security: never run as root)
docker exec my-app id
# EXPECT: uid=1000(app) or similar non-root user
# BAD: uid=0(root) -> missing USER directive in Dockerfile (security risk)

# Step 8 — READ-ONLY CHECK (security: filesystem hardened)
docker inspect my-app:1 | grep -i "readonly\|ReadonlyRootfs"
# EXPECT: true (if --read-only was used at runtime)
# If false -> add --read-only --tmpfs /tmp to docker run

# Step 9 — VULNERABILITY SCAN (security: no known CVEs)
trivy image my-app:1
# EXPECT: 0 HIGH/CRITICAL vulnerabilities
# BAD: vulnerabilities found -> update base image or dependencies, rebuild

# Step 10 — NETWORK + VOLUME CHECK
docker inspect my-app:1 | grep -A 5 "Networks"
docker inspect my-app:1 | grep -A 5 "Mounts"
# EXPECT: default bridge (no custom network unless compose), no bind mounts (stateless)
# If bind mounts visible -> not production-ready, use named volumes

# Step 11 — LOGS (verify clean startup)
docker logs my-app:1
# EXPECT: uvicorn/gunicorn started message, no errors
# ERROR "ModuleNotFoundError" -> requirements.txt missing that package
# ERROR "address already in use" -> port conflict

# Step 12 — CLEAN (remove container)
docker stop my-app && docker rm my-app
# EXPECT: container removed
# Use --rm flag for automatic cleanup: docker run --rm ...
