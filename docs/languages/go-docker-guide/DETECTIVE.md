# GO DOCKER DETECTIVE — 10 Steps for ANY Go Application

Run these in ANY Go application folder to gather all information needed for a Dockerfile.

## Step 1 — Go Version

```bash
grep "^go " go.mod
```

- What you see: `go 1.22.0`
- What you use: `FROM golang:<minor>-alpine` (minor version follows go.mod — e.g. `go 1.22` → `golang:1.22-alpine`)

---

## Step 2 — Port Number

```bash
grep -rn "router.Run\|\.Run(" --include="*.go" .
```

- What you see: `./main.go:59: router.Run(":3001")`
- What you use: `EXPOSE 3001`
- The number after the colon is the port

---

## Step 3 — Health Endpoint

```bash
grep -rn "/health\|/healthz" --include="*.go" .
```

- What you see: `./main.go:53: router.GET("/health", ...)`
- What you use: `/health` in HEALTHCHECK command
- Common paths: `/health`, `/healthz`, `/ping`

---

## Step 4 — HTTPS Check

```bash
grep -rn "tls\|https\|azidentity\|azure\|mongo.*ssl\|crypto/tls\|x509\|certificate\|ssl\|InsecureSkipVerify" --include="*.go" .
```

| Pattern | What it Means |
|---|---|
| `tls` | TLS/SSL configuration (encryption) |
| `https` | HTTPS connections |
| `azidentity` | Azure identity authentication (uses HTTPS) |
| `azure` | Azure services (always HTTPS) |
| `mongo.*ssl` | MongoDB with SSL enabled |
| `crypto/tls` | Go's TLS package import |
| `x509` | Certificate verification code |
| `certificate` | Certificate-related code |
| `ssl` | Old name for TLS |
| `InsecureSkipVerify` | TLS skip flag (still needs certificates) |

- If ANY found → add `RUN apk --no-cache add ca-certificates` to Dockerfile
- If NONE found → skip this line

---

## Step 5 — CGO Check

```bash
grep -rn "cgo\|sqlite\|mattn\|go-sqlite\|#cgo\|LDFLAGS\|CFLAGS\|gcc\|musl\|pkg-config" --include="*.go" .
```

| Pattern | What it Means |
|---|---|
| `cgo` | Direct CGO usage |
| `sqlite` | SQLite database (needs C library) |
| `mattn` | Popular SQLite Go wrapper (uses CGO) |
| `go-sqlite` | SQLite Go wrapper (uses CGO) |
| `#cgo` | CGO directives in comments |
| `LDFLAGS` | Linker flags (C library linking) |
| `CFLAGS` | C compiler flags |
| `gcc` | C compiler references |
| `musl` | C standard library (Alpine) |
| `pkg-config` | C library discovery tool |

- If ANY found → CGO is needed, do NOT set `CGO_ENABLED=0`
- If NONE found → use `CGO_ENABLED=0` in build command

---

## Step 6 — Version Variable

```bash
grep -rn "var version\|ldflags\|-X main" --include="*.go" .
```

- If found → use `-ldflags "-X main.version=$APP_VERSION"` in build command
- If NOT found → skip `-ldflags`

---

## Step 7 — Environment Variables

```bash
grep -rn "os.Getenv" --include="*.go" .
```

- Lists all environment variables the app reads
- You need to provide these at runtime (via docker-compose or `-e` flag)
- Common variables: database URIs, API keys, queue connections

---

## Step 8 — Build Command

```bash
grep -rn "go build" --include="*.go" --include="Makefile" --include="*.sh" .
```

- Shows how the app is built
- Look for special flags: `-ldflags`, `-tags`, `-mod`

---

## Step 9 — Binary Name

```bash
grep -rn "go build.*-o" --include="*.go" --include="Makefile" --include="*.sh" --exclude=create-dockerfile.sh --exclude=Dockerfile* --exclude=.dockerignore* .
```

- The `-o` flag tells you the binary name
- Example: `go build -o main .` → binary is `main` → `CMD ["./main"]`
- If no `-o` flag → binary name is the folder name
- TRAP (bug-045): never scan the generator itself — a `create-dockerfile.sh`
  copy inside the project self-matches its own template lines and yields the
  literal string `${BINARY}`. The generator excludes itself plus its own
  outputs. Same for make/shell refs (`-o $(BIN)`, `-o ${OUT}`): not names,
  fall back to the folder name.
- Main package (bug-046): if `./cmd/<binary>/main.go` (or a single
  `./cmd/*/main.go`) exists, build that path (`go build -o NAME ./cmd/NAME`),
  not `.` — building `.` fails when main lives under `cmd/` (chartmuseum).
- ldflags symbols (bug-046): `-X` targets come from the project's own build
  line (`main.Version`, `main.Revision`), mapped to `ARG APP_VERSION` /
  `ARG REVISION` — never guess the case.

---

## Step 10 — Dependencies

```bash
cat go.mod
```

- Shows all third-party packages
- Helps you understand what the app does
- Look for: web frameworks, database drivers, cloud SDKs

---

## Quick Reference

| Step | Command | What to Do |
|---|---|---|
| Go version | `grep "^go " go.mod` | Use `golang:XX-alpine` |
| Port | `grep -rn "router.Run" --include="*.go" .` | Use `EXPOSE XXXX` |
| Health | `grep -rn "/health" --include="*.go" .` | Use in HEALTHCHECK |
| HTTPS | `grep -rn "tls\|https\|azure" --include="*.go" .` | If found → `ca-certificates` |
| CGO | `grep -rn "cgo\|sqlite\|mattn" --include="*.go" .` | If NOT found → `CGO_ENABLED=0` |
| Version var | `grep -rn "var version" --include="*.go" .` | If found → `-ldflags` |
| Env vars | `grep -rn "os.Getenv" --include="*.go" .` | List all, add to runtime |
| Build cmd | `grep -rn "go build" --include="*.go" .` | Check for special flags |
| Binary name | `grep -rn "go build.*-o" --include="*.go" .` | Use in CMD |
| Dependencies | `cat go.mod` | Understand the app |

---

## Run All Steps at Once

```bash
./detect.sh
```

The `detect.sh` script runs all 10 grep commands automatically.
