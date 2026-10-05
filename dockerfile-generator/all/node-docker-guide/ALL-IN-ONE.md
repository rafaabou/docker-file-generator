# NODE DOCKER GUIDE — ALL IN ONE
# Production-Grade Dockerfiles for ANY Node.js Application

---

# PART 1: RECONNAISSANCE — 10 Steps (see DETECTIVE.md for full detail)

1. `grep -A 5 '"scripts"' package.json` → start command → CMD
   (CLI wrapper like `fastify start` MUST be preserved — bare `node`
   on a plugin file exits silently.)
2. `grep '"main"' package.json` → entry file (plain apps only).
3. engines / `.nvmrc` → Node major → `FROM node:<major>-alpine`.
4. Lockfile name → manager: package-lock=npm ci, yarn.lock=yarn,
   pnpm-lock=pnpm, bun.lockb=bun. Receipt decides, never mix.
5. `listen|PORT` in code → port → EXPOSE (default 3000, PENCIL→log).
6. `/health|/ping` route → HEALTHCHECK path (none → skip block).
7. `process.env.X` list + `.env.example` → `-e` flags (bare=required,
   `||` default=optional).
8. Native modules (bcrypt/sharp/sqlite3) → builder gets
   `python3 make g++`.
9. Framework (`fastify`/`express`/`@nestjs`/`next`) → start shape:
   fastify=start script, nestjs=build+dist, next=build+start.
10. `scripts.test` → run on host (proves version choice, ships nothing).

---

# PART 2: TEMPLATES (see *-DOCKERFILE files)

- **FASTIFY-DOCKERFILE** — two-stage, `CMD ["npm", "start"]`, tini,
  non-root, health. Source proof: order-service :3000.
- **EXPRESS-DOCKERFILE** — same armor; CMD = start script or
  `node <main>` (express listens directly — no trap).
- **NESTJS-DOCKERFILE** — full `npm ci` (build needs devDeps) +
  `npm run build` + `npm prune --omit=dev`; runtime copies
  `dist/` only; CMD `node dist/main.js`.

All templates: `ENV NODE_ENV=production`, `EXPOSE <port>`,
`USER app`, `ENTRYPOINT [tini]` + CMD, `YOUR_*` placeholders marked.

---

# PART 3: DOCKERIGNORE (see DOCKERIGNORE-TEMPLATE)

Never pack: `node_modules/` (poisons the image), `.git/`, `*.md`,
tests, `dist/` (rebuilt), `.env` (secrets!), Dockerfiles.
Carve-outs: keep `!.env.example` as documentation.

---

# PART 4: VERIFY (see VERIFY-CHECKLIST.md, 12 steps)

build → run (stays up?) → health → logs (`listening at` = PEN) →
npm test outside → no dev toolbox in image → non-root → size →
polite stop (~1s) → env complete → trivy scan → clean.

---

# PART 5: ERRORS (see ERROR-CATALOG.md)

Build: lockfile sync, missing module (omit-dev ate a runtime import),
node-gyp (add build tools), wrong directory. Runtime: silent exit
(CMD trap — #1 Node killer), module-not-found (dist missing),
connection refused (port/bind/path), EACCES as app user (volume it),
missing env (compare Step 7 list vs `-e` flags).
