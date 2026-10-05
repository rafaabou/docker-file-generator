# NODE DOCKER DETECTIVE — 10 Steps for ANY Node.js Application

Run these in ANY Node.js application folder to gather all information needed for a Dockerfile.

## Step 1 — Start Command (scripts.start)

```bash
grep -A 5 '"scripts"' package.json
```

- What you see: `"start": "fastify start -l info app.js"`
- What you use: `CMD ["npm", "start"]` (preserves the real command)
- TRAP: `node app.js` on a fastify/fastify-cli app defines the plugin
  but never listens — the container exits silently. If `scripts.start`
  runs a CLI wrapper (`fastify start`, `nest start`), keep it in CMD.
- If no `scripts.start`: fall back to the `main` field (Step 2).

---

## Step 2 — Entry File (main field)

```bash
grep '"main"' package.json
```

- What you see: `"main": "app.js"` (or `index.js`, `server.js`, `dist/main.js`)
- What you use: the file CMD would run for plain apps:
  `CMD ["node", "index.js"]`
- Only valid when Step 1 has no CLI wrapper. A file that only
  `module.exports = ...` (defines, never listens) MUST NOT be run
  with bare `node`.

---

## Step 3 — Node Version (engines / nvmrc)

```bash
grep -A 2 '"engines"' package.json; ls .nvmrc .node-version 2>/dev/null; cat .nvmrc 2>/dev/null
```

- What you see: `"node": ">=20"` or `.nvmrc` containing `20`
- What you use: `FROM node:20-alpine` (match major version)
- If NOTHING: nobody pinned it — YOU choose (20 = safe LTS), then
  `npm test` proves the choice. Record it as decided, not found.

---

## Step 4 — Package Manager (lockfile)

```bash
ls package-lock.json yarn.lock pnpm-lock.yaml bun.lockb 2>/dev/null
```

- What you see: one of the four files
- What you use:
  - `package-lock.json` → `COPY package*.json ./` + `RUN npm ci --omit=dev`
  - `yarn.lock` → `COPY package.json yarn.lock ./` + `RUN yarn install --frozen-lockfile --production`
  - `pnpm-lock.yaml` → `COPY package.json pnpm-lock.yaml ./` + `RUN pnpm install --frozen-lockfile --prod`
  - `bun.lockb` → `COPY package.json bun.lockb ./` + `RUN bun install --production`
- RULE: the receipt decides — never mix managers.

---

## Step 5 — Port Number

```bash
grep -rn "listen\|PORT" --include="*.js" --include="*.ts" --include="*.mjs" --exclude-dir=node_modules --exclude-dir=dist . | head -5
```

- What you see: `app.listen(3000)` (PEN) or nothing (PENCIL → default)
- What you use: `EXPOSE <port>`
- Framework defaults: fastify/express 3000, NestJS 3000, Next.js 3000.
  No clue in code = default + verify from the `listening at` log line.
- Reject impostors: `http://...:5001` inside a URL you CALL is the
  neighbor's port, not yours. `listen`/`bind` = ours.

---

## Step 6 — Health Endpoint

```bash
grep -rn "/health\|/healthz\|/ping\|/ready" --include="*.js" --include="*.ts" --exclude-dir=node_modules . | head -5
```

- What you see: `fastify.get('/health', ...)` or `app.get('/health', ...)`
- What you use: `/health` in the HEALTHCHECK command
- If NOTHING: skip HEALTHCHECK (never invent an endpoint).

---

## Step 7 — Environment Variables

```bash
grep -rhoP "process\.env\.\w+" --include="*.js" --include="*.ts" --exclude-dir=node_modules . | sort -u
```

- What you see: `process.env.PORT`, `process.env.DATABASE_URL`, ...
- What you use: required (bare read) → `-e` flags at `docker run`;
  optional (`|| default`) → bake default with `ENV` or omit.
- ALSO check: `.env.example` file — it IS the settings list, copy it
  as the reference (never commit a real `.env` into the image).

---

## Step 8 — Native Modules (build tools?)

```bash
grep -E '"(bcrypt|sharp|sqlite3|canvas|node-sass|better-sqlite3|microtime)"' package.json
```

- What you see: a match, or nothing
- What you use: match → builder needs `python3 make g++`
  (`RUN apk add --no-cache python3 make g++` on alpine).
  No match → plain install, no build tools.

---

## Step 9 — Framework (start-shape confirmation)

```bash
grep -E '"(fastify|express|@nestjs/core|koa|hapi|next)"' package.json
```

- fastify + fastify-cli → CMD must be the start script (Step 1 trap).
- NestJS → needs `RUN npm run build` first, CMD `node dist/main.js`.
- express/plain → CMD `node <main>` is correct.
- next → `npm run build` at build time, CMD `npm start` (serves `.next`).

---

## Step 10 — Test Command (proves the box later)

```bash
grep -A 3 '"scripts"' package.json | grep '"test"'
```

- What you see: `"test": "tap ..."`, `"test": "jest"`, or nothing
- What you use: run it on the host BEFORE building (green = your
  version choice from Step 3 is proven). Tests never ship
  (`--omit=dev` drops jest/tap/vitest from the image).
