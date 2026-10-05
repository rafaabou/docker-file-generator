# ERROR CATALOG — Node.js: Common Errors + Fixes

## BUILD ERRORS (docker build)

### "npm ci can only install packages when your package.json and package-lock.json are in sync"
FIX: Lockfile outdated. Run `npm install` on host to re-sync, then rebuild.
PROOF: `git diff --stat package-lock.json` should show the sync commit.

### "Cannot find module 'X'"
FIX: `npm ci --omit=dev` removed a package that code imports at runtime
(usually a test tool wrongly imported in src/).
PROOF: `grep -rn "require('X')\|from 'X'" src routes plugins` — move X to
dependencies, or remove the import.

### "gyp ERR! build error" / node-gyp failures
FIX: Native module needs a compiler. Add to builder stage:
`RUN apk add --no-cache python3 make g++` (Detective Step 8).
PROOF: Step 8 grep lists bcrypt/sharp/sqlite3/canvas.

### "COPY failed: no source files ... package*.json"
FIX: Wrong directory — no package.json here.
PROOF: `ls package.json` must succeed; `cd` to the app folder first.

## RUNTIME ERRORS (docker run / curl)

### Container exits immediately (code 0), no logs, nothing listens
FIX: CMD runs a file that only DEFINES the app (`node app.js` on a
fastify plugin). Preserve the start script: `CMD ["npm", "start"]`.
PROOF: `docker logs <name>` is empty; package.json `scripts.start`
runs a CLI wrapper. See FASTIFY-DOCKERFILE + Detective Step 1.

### "Error: Cannot find module '/app/app.js'"
FIX: `main` field points at a file that was never copied (or
TypeScript not compiled — dist/ missing).
PROOF: `docker run --rm <img> ls /app`; for NestJS check `dist/main.js`
exists (add `RUN npm run build`).

### "connection refused" on curl localhost:PORT/health
FIX (one of): wrong `-p` mapping vs EXPOSE; app listens on
`127.0.0.1` instead of `0.0.0.0` (fix the listen call, not Docker);
HEALTHCHECK path wrong (check Detective Step 6).
PROOF: `docker logs <name>` shows the real `listening at` line.

### "EACCES: permission denied" writing files
FIX: Running as `app` user (correct!) but code writes into the image
(e.g. logs/, uploads/). Mount a volume or set a writable path via env.
PROOF: `docker exec <name> id` shows non-root; app config shows the path.

### Env-dependent crash ("missing setting", "undefined")
FIX: A required `process.env.X` was not passed. Add `-e X=...` or
`--env-file .env` to `docker run`.
PROOF: Detective Step 7 list vs your `-e` flags, one by one.
