# Any Repo, Any Language — Dockerfile Zero to Hero

One method, every language, any stranger's code. Learn the method once
(Part 1), look up the language row (Part 2), attack the repo (Part 3).

Rule of the whole guide: **code gives variables, craft gives constants.**

---

## Part 1 — The Method (condensed)

### The extraction sheet (fill ALL blanks BEFORE line 1)

```
PROJECT: ___________
1. LANGUAGE  = ___________ (which fingerprint file? ___________)
2. STARTS HOW = ___________ (exact start command from the card)
3. VERSION   = ___________ (or "none → I choose ___")
4. INSTALLER = ___________ (which lockfile? ___________)
5. PORT      = ___________ (PEN 🖊️ or PENCIL ✏️?)
6. SETTINGS  = ___________ (env names, required vs backup?)
7. HEALTH    = ___________ (route path, or "none → skip")
8. SPECIAL   = ___________ (git deps? native code? data files? or "none")
```

A blank you cannot fill = a question to answer (run it, read the log,
ask the dev) — never a guess baked into the file.

### PEN vs PENCIL (the honesty rule)

- **PEN 🖊️** = saw it in code (`port: 3002`, `router.Run(":3001")`).
- **PENCIL ✏️** = framework default or guess (`fastify` → 3000).
- PENCIL becomes PEN at runtime: the `listening at ...:NUMBER` log line
  is the proof. No docs needed, ever.

### The 4-move port hunt

1. Open the starter file → follow its arrow (`run(...)`, `listen(...)`).
2. List its folder → open the config/startup-smelling file.
3. Eyes for `port` / `bind` / `listen` → candidate number.
4. Check it's OURS (we `bind`/`listen` it) not THEIRS (we call a URL).
   `bind`/`listen`/`port:` = ours. `http://`/`url`/`host` = neighbor's.

### Required vs optional settings

- `process.env.X` / `env::var("X")` / `os.getenv("X")` bare = REQUIRED.
- With `||` / `unwrap_or` / `if-check` backup = OPTIONAL (has default).
- Each name → future `-e` flag. Miss a required one = loud crash
  at startup (easy to fix, impossible to miss).

### The 14 armor ingredients (craft constants — memorize once)

1. Pinned base (`:20-alpine`, never `:latest`) — reproducibility.
2. `WORKDIR /app` — one table, no scattered files.
3. OS tools only what the app needs (`--no-cache` / `rm -rf` catalog).
4. Manifests first, install (the cache trick — install memorized).
5. Source second (daily edits rebuild only this layer).
6. Build step for compiled languages (`cargo build --release`, …).
7. `ENV` — race mode + baked settings.
8. `EXPOSE` — door label (label only; `-p` opens it).
9. Non-root `USER` — owner builds, guest serves.
10. `HEALTHCHECK` — knock on your own door every 30s.
11. Init/tini + `ENTRYPOINT` — polite stops (finish visitors first).
12. `VOLUME` only if proven — no proof = no drawer.
13. `.dockerignore` — never pack `node_modules/.git/.env`; never
    exclude a file the app reads by relative path (the `.wasm` trap).
14. Multi-stage — messy builder → clean travel box (`COPY --from`).

### The 7 verbs (a Dockerfile is a recipe, nothing more)

`FROM` (which kitchen) → `WORKDIR` (which table) → `COPY` (bring it) →
`RUN` (cook NOW, at build) → `ENV` (remember this) → `EXPOSE` (door
label) → `CMD`/`ENTRYPOINT` (run THIS at every start).

---

## Part 2 — Per-Language Reference

Same 7 columns every row. Versions below are sane defaults —
verify against the card, then pin.

### 1. Node.js (JavaScript / TypeScript)

- Fingerprint: `package.json` (+ `package-lock.json` / `yarn.lock` /
  `pnpm-lock.yaml` decides the installer).
- Card: `scripts.start` = HOW it starts; `engines` = version hint.
- Installer: `npm ci` (npm), `yarn install --frozen-lockfile` (yarn),
  `pnpm install --frozen-lockfile` (pnpm). Production: skip dev
  (`--omit=dev`).
- Starts how: `scripts.start` content (e.g. `fastify start -l info
  app.js`). TRAP: `main` file may only DEFINE the app (fastify
  plugin) — `node app.js` then exits silently. If `scripts.start`
  runs a CLI (`fastify start`, `nest start`), preserve it in CMD.
- Port default: 3000 (fastify/express convention) — PENCIL until log.
- Base: `node:20-alpine`.
- Specials: native modules (bcrypt/sharp/sqlite3) need build tools
  in builder; `NODE_ENV=production` always.

### 2. Python

- Fingerprint: `requirements.txt` (== pins) or `pyproject.toml`.
- Card: the requirements file IS card + receipt (if `==` pinned).
- Installer: `pip install --no-cache-dir -r requirements.txt`.
  pytest/lint packages in the file = toolbox (split them out or
  accept them; never import them at runtime).
- Starts how: `uvicorn main:app` (FastAPI) / `gunicorn ... wsgi:app`
  / `python main.py`. `main:app` = file `main.py`, object `app` —
  same define/call trap family as Node: the object must be SERVED.
- Port default: 8000 (uvicorn) — PENCIL until log.
- Base: `python:3.12-alpine` (needs `gcc musl-dev` in builder for
  compiled wheels; or use `-slim` Debian to skip that pain).
- Specials: `ddtrace-run` prefix when ddtrace is used; ML images
  need `libgomp`/blas libs at runtime.

### 3. Go

- Fingerprint: `go.mod` (note the `toolchain` line!) + `go.sum`.
- Card: `go 1.22.0` line = compiler version; `require` = suppliers.
- Installer/compiler: `go mod download` then `go build -o app .`.
  Static binary by default (`CGO_ENABLED=0`) → can run on `scratch`.
- Starts how: `./app` (the compiled machine). Entry = `main.go`,
  `func main()`.
- Port: usually IN CODE (`router.Run(":3001")`, `ListenAndServe`) —
  PEN. gin/fiber/chi all take the address explicitly.
- Base: builder `golang:<minor>-alpine` (minor follows go.mod); runner
  `alpine:3.24.1` + `tini ca-certificates wget` (scratch needs CA certs
  copied manually for HTTPS!).
- Specials: `go.sum` must travel with `go.mod` (else download fails
  with `--mod=readonly`); private modules need `GOPRIVATE` + git.

### 4. Rust

- Fingerprint: `Cargo.toml` + `Cargo.lock`.
- Card: `[[bin]] path/name` = starter file + machine name;
  `[dependencies]` suppliers; `[dev-dependencies]` toolbox.
- Installer/compiler: `cargo build --release --locked`
  (`--locked` = obey receipt, refuse on mismatch).
- Starts how: `./<name>` (the binary). No interpreter, no wrapper.
- Port: often IN CODE (`TcpListener::bind`, `port: 3002`) — PEN.
  Check `0.0.0.0` (Docker-ready) vs `127.0.0.1` (box-shut!).
- Base: builder `rust:1.89-alpine`; runner `alpine:3.24.1`.
  RULE: builder needs `musl-dev pkgconfig openssl-dev openssl-libs-static`
  (musl links statically - openssl-dev alone fails with "cannot find -lssl").
  Cache trick has a trap: the dummy `fn main(){}` compiles DURING the build
  (new stamp), then real sources arrive with OLDER stamps, so cargo says
  Fresh and ships the EMPTY dummy. Fix: `find . -path ./target -prune
  -o -name '*.rs' -exec touch -c {} +` before the final build (deps cached,
  only your app recompiles).
- Specials: `reqwest` → runtime needs `ca-certificates` + `openssl`;
  data files read by RELATIVE path (`.wasm`) must be COPY'd to the
  identical relative spot + carved out of `.dockerignore`.

### 5. Java / Maven

- Fingerprint: `pom.xml` (+ `mvnw` wrapper = use it, pins Maven).
- Card: `<artifactId>` name, `<properties>` versions, dependencies.
- Installer/compiler: `./mvnw -B package -DskipTests` (or with
  tests in CI). Result: `target/*.jar`.
- Starts how: `java -jar target/app.jar` (Spring Boot) or
  `java -cp` for plain jars.
- Port default: 8080 (Spring/Tomcat convention) — PENCIL until log.
- Base: builder `maven:3.9-eclipse-temurin-21`; runner
  `eclipse-temurin:21-jre-alpine` (21 = default when nothing pinned).
- Specials: layer the jar (`spring-boot:repackage` + jarmode) for
  cache; `JAVA_OPTS` env for memory (`-Xmx`) in boxes.

### 6. Java / Gradle + Kotlin

- Fingerprint: `build.gradle` / `build.gradle.kts` (+ `gradlew`).
- Same shape as Maven: `./gradlew build -x test` →
  `build/libs/*.jar` (bootJar/shadowJar for fat jars).
- Starts how: `java -jar build/libs/app.jar`. Kotlin/Spring/Ktor
  all end at a jar.
- Port default: 8080 — PENCIL until log.
- Base: builder `gradle:8.5-jdk21-alpine`; runner same temurin JRE.
- Specials: Gradle cache (`~/.gradle`) is HUGE — multi-stage keeps
  it out of the travel box; Kotlin needs no extras beyond the JDK.

### 7. Ruby

- Fingerprint: `Gemfile` + `Gemfile.lock` (receipt — both travel).
- Installer: `bundle config set --local without 'test development' && bundle install`.
- Starts how: `bundle exec puma` / `rails server` (never bare `ruby`
  for apps — same wrapper-trap family as fastify).
- Port default: 3000 (Rails/Puma convention) — PENCIL until log.
- Base: `ruby:3.2-alpine` (native gems need `build-base` in builder).
- Specials: `SECRET_KEY_BASE`/`RAILS_MASTER_KEY` at runtime (never
  baked); assets need `bundle exec rails assets:precompile` at build.

### 8. PHP

- Fingerprint: `composer.json` + `composer.lock`.
- Installer: `composer install --no-dev --optimize-autoloader`
  (multi-stage: `COPY --from=composer:2` or install composer in
  builder only).
- Starts how: php-fpm behind a server, or `php artisan serve`
  (Laravel) / Apache module. Entry varies most here — read the card
  + framework docs.
- Port default: 8080 — PENCIL until log.
- Base: `php:8.2-fpm-alpine` (follows composer.json ^php) (+ nginx sidecar) or
  `php:8.3-apache` (all-in-one).
- Specials: extensions (`docker-php-ext-install pdo_mysql opcache`)
  decided by framework needs; `APP_KEY` at runtime, never baked.

### 9. C# / .NET

- Fingerprint: `*.csproj` / `*.sln` (+ `global.json` pins the SDK).
- Installer/compiler: `dotnet publish -c Release -o /app/out`
  (self-contained or framework-dependent — card decides).
- Starts how: `dotnet App.dll` (framework-dependent) or `./App`
  (self-contained single file).
- Port default: 8080 (`ASPNETCORE_URLS`) — PENCIL until log.
- Base: builder `mcr.microsoft.com/dotnet/sdk:8.0`; runner
  `mcr.microsoft.com/dotnet/aspnet:8.0` (or `runtime-deps` for
  self-contained).
- Specials: two restore layers (csproj first, then source) for
  cache; `DOTNET_EnableDiagnostics=0` + non-root in production.

### 10. Elixir

- Fingerprint: `mix.exs` + `mix.lock`.
- Installer/compiler: `mix deps.get --only prod` then
  `mix release` (the release IS the travel box content).
- Starts how: the release binary (`/app/bin/server start` inside
  the release).
- Port default: 4000 (Phoenix convention) — PENCIL until log.
- Base: builder `elixir:1.15-alpine` (follows .tool-versions); runner slim/erlang-only.
- Specials: `SECRET_KEY_BASE` + `PHX_HOST` at runtime; releases
  need `MIX_ENV=prod` at BUILD time (baked in, unlike runtime env).

### 11–14. Swift / Scala / Haskell / Clojure (compact rows)

- **Swift** — `Package.swift`; `swift build -c release` → binary in
  `.build/release/`; port in code (Vapor default 8080); base
  `swift:5.10-amazonlinux2` builder + `amazonlinux:2023` runner.
- **Scala (sbt)** — `build.sbt`; `sbt stage`/`assembly` → fat jar;
  `java -jar`; port 8080/9000 (Play!); temurin JRE runner.
  Needs `mainClass` or the CMD is a TODO (honest generator warns).
- **Haskell (stack/cabal)** — `stack.yaml`/`*.cabal`;
  `stack build --copy-bins` → binary; port in code (Servant/Yesod
  default 8080); builder haskell image + slim runner.
- **Clojure** — `project.clj` (leiningen) / `deps.edn` (tools.deps);
  `lein uberjar` → standalone jar; `java -jar`; port 3000 (Ring
  convention); temurin JRE runner.

Same method in all four: card → installer → binary/jar → run it.

---

## Part 3 — New-Repo Attack Order (the 30-minute routine)

1. `ls` the repo root → fingerprints → language(s). (2 min)
2. Open the card → start command, version hints, installer,
   specials scan (git deps? native? data?). (5 min)
3. Entry file → follow the start chain → config/startup →
   port hunt (4 moves) → PEN/PENCIL. (8 min)
4. Same files → env hunt (required vs backup) + health hunt.
   (8 min)
5. Fill the 8-blank sheet. Empty blank = question, not guess.
   (3 min)
6. Write the Dockerfile (variables from sheet + armor constants).
   (3 min)
7. `docker build` → `docker run` → read the `listening` line
   (pencils → pens) → `curl` the health door. (1 min + build time)

Total thinking time: ~30 minutes per service, most of it reading.
The build runs itself while you start the next service's sheet.

---

## Trap catalog (sprung personally during these lessons)

1. `node app.js` on a fastify plugin — defines, never listens,
   exits silent. Preserve `scripts.start`.
2. Port from neighbor's URL (`AI_SERVICE_URL:5001`) painted on our
   door — `bind`/`listen` = ours, URLs = theirs.
3. Relative data path (`.wasm`) + `tests/` in `.dockerignore` —
   the app looks for a file you excluded. Carve it out.
4. `127.0.0.1` default URL inside a box — correct on PC, dead in
   a container. Repoint with `-e` per environment.
5. Unquoted `VOLUME [ /app/data]` + single `\` line endings —
   silent Dockerfile corruption. Quote + double in heredocs.
6. Missing TLS at runtime (reqwest/JVM/Python HTTPS) — builder
   headers ≠ runtime libraries; ship both, in the right kitchen.
7. No `engines`/pin anywhere — YOU choose, then `npm test` /
   `cargo test` proves it. Unpinned = your decision, recorded.
8. Stale dummy binary (bug-042) — the cache-trick dummy compiles during
   the build with a NEW stamp; real sources arrive older, cargo says
   Fresh, the image ships an EMPTY main (container exits 0, prints
   nothing). Touch crate sources before the final build.

*Written from the order-service (Node) and product-service (Rust)
lessons, generalized to all 15 generator targets (14 langs + SPA). Method works on
any repo, any language, with code alone — no README, no old
Dockerfiles needed.*
