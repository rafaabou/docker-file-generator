# GO DOCKER GUIDE — ALL IN ONE
# Production-Grade Dockerfiles for ANY Go Application
# From First Principles to Production

---

# PART 1: RECONNAISSANCE — 10 Steps for ANY Go Application

Run these in ANY Go application folder to gather all information needed for a Dockerfile.

## Step 1 — Go Version

```bash
grep "^go " go.mod
```

- What you see: `go 1.22.0`
- What you use: `FROM golang:<minor>-alpine` (minor follows go.mod/toolchain, e.g. 1.22)

## Step 2 — Port Number

```bash
grep -rn "router.Run\|\.Run(" --include="*.go" .
```

- What you see: `./main.go:59: router.Run(":3001")`
- What you use: `EXPOSE 3001`

## Step 3 — Health Endpoint

```bash
grep -rn "/health\|/healthz" --include="*.go" .
```

- What you see: `./main.go:53: router.GET("/health", ...)`
- What you use: `/health` in HEALTHCHECK command

## Step 4 — HTTPS Check

```bash
grep -rn "tls\|https\|azidentity\|azure\|mongo.*ssl\|crypto/tls\|x509\|certificate\|ssl\|InsecureSkipVerify" --include="*.go" .
```

- If ANY found → add `RUN apk --no-cache add ca-certificates`
- If NONE found → skip this line

## Step 5 — CGO Check

```bash
grep -rn "cgo\|sqlite\|mattn\|go-sqlite\|#cgo\|LDFLAGS\|CFLAGS\|gcc\|musl\|pkg-config" --include="*.go" .
```

- If ANY found → CGO is needed, do NOT set `CGO_ENABLED=0`
- If NONE found → use `CGO_ENABLED=0` in build command

## Step 6 — Version Variable

```bash
grep -rn "var version\|ldflags\|-X main" --include="*.go" .
```

- If found → use `-ldflags "-X main.version=$APP_VERSION"`
- If NOT found → skip `-ldflags`

## Step 7 — Environment Variables

```bash
grep -rn "os.Getenv" --include="*.go" .
```

- Lists all environment variables the app reads
- Provide these at runtime via docker-compose or `-e` flag

## Step 8 — Build Command

```bash
grep -rn "go build" --include="*.go" --include="Makefile" --include="*.sh" .
```

- Shows how the app is built
- Look for special flags

## Step 9 — Binary Name

```bash
grep -rn "go build.*-o" --include="*.go" --include="Makefile" --include="*.sh" --exclude=create-dockerfile.sh --exclude=Dockerfile* --exclude=.dockerignore* .
```

- The `-o` flag tells you the binary name
- Example: `go build -o main .` → `CMD ["./main"]`
- TRAP (bug-045): exclude the generator itself — its own template lines
  self-match and yield a literal `${BINARY}`. Make/shell refs
  (`-o $(BIN)`) are not names either; fall back to the folder name.
- Main package (bug-046): build `./cmd/<binary>` when main lives there, not
  `.`. ldflags `-X` symbols come from the project's own build line
  (`ARG APP_VERSION` / `ARG REVISION`).

## Step 10 — Dependencies

```bash
cat go.mod
```

- Shows all third-party packages
- Helps understand what the app does

---

# PART 2: GO BASICS — What You Need to Know

## Compiled vs Interpreted

**Interpreted (Python):** Interpreter reads line by line, needs Python installed
**Compiled (Go):** Compiler creates single binary, runs anywhere

## package main + func main()

```go
package main    // "This is a standalone program"

func main() {   // "Here is where the program starts"
    // code here
}
```

## Imports

```go
import (
    "log"                    // Standard library
    "github.com/gin-gonic/gin"  // Third-party package
)
```

## Structs

```go
type Order struct {
    OrderID    string `json:"orderId"`
    CustomerID string `json:"customerId"`
    Items      []Item `json:"items"`
    Status     Status `json:"status"`
}
```

## Interfaces

```go
type OrderRepo interface {
    GetPendingOrders() ([]Order, error)
    GetOrder(id string) (Order, error)
    InsertOrders(orders []Order) error
    UpdateOrder(order Order) error
}
```

## Functions vs Methods

```go
// Function (standalone)
func add(a int, b int) int {
    return a + b
}

// Method (attached to struct)
func (r *MongoDBOrderRepo) GetPendingOrders() ([]Order, error) {
    // code here
}
```

---

# PART 3: GIN Dockerfile Template

```dockerfile
# Stage 1: Build
FROM golang:${GO_MINOR}-alpine AS builder
WORKDIR /app
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -o main .

# Stage 2: Runtime
FROM alpine:3.24.1
RUN apk add --no-cache tini ca-certificates wget
COPY --from=builder /app/main .
EXPOSE 3001
ENV APP_VERSION=0.1.0
RUN addgroup -S app && adduser -S app -G app
USER app
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD wget -qO- http://localhost:3001/health || exit 1
CMD ["./main"]
```

Fill from detective: YOUR_PORT = Step 2, YOUR_HEALTH = Step 3, YOUR_BINARY = Step 9

---

# PART 4: STDLIB Dockerfile Template

```dockerfile
# Stage 1: Build
FROM golang:${GO_MINOR}-alpine AS builder
WORKDIR /app
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -o main .

# Stage 2: Runtime
FROM alpine:3.24.1
RUN apk add --no-cache tini ca-certificates wget
COPY --from=builder /app/main .
EXPOSE 8080
ENV APP_VERSION=0.1.0
RUN addgroup -S app && adduser -S app -G app
USER app
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD wget -qO- http://localhost:8080/health || exit 1
CMD ["./main"]
```

---

# PART 5: DOCKERIGNORE Template

```
.git
.gitignore
README.md
*.md
docs/
*_test.go
test/
tests/
testdata/
*.exe
*.dll
*.so
*.dylib
main
bin/
dist/
build/
.vscode/
.idea/
Dockerfile
.dockerignore
docker-compose*.yml
.env
.env.*
environment.sh
vendor/
Makefile
.DS_Store
go.sum
```

---

# PART 6: VERIFY CHECKLIST — 12 Steps

## Step 1 — BUILD
```bash
docker build -t my-go-app:1 .
```
EXPECT: green, no errors

## Step 2 — RUN
```bash
docker run -d -p 3001:3001 --name my-go-app my-go-app:1
```
EXPECT: container starts, no crash

## Step 3 — HEALTH
```bash
curl -s localhost:3001/health
```
EXPECT: `{"status":"ok","version":"..."}`

## Step 4 — TESTS OUTSIDE
```bash
go test ./...
```
EXPECT: all tests pass

## Step 5 — PROOF MINIMAL
```bash
docker run --rm my-go-app:1 ls -la /
```
EXPECT: only `main` binary

## Step 6 — LAYERS
```bash
docker history my-go-app:1
```
EXPECT: binary is small (~5-10MB)

## Step 7 — NON-ROOT CHECK
```bash
docker exec my-go-app id
```
EXPECT: `uid=1000(app)`

## Step 8 — READ-ONLY CHECK
```bash
docker inspect my-go-app:1 | grep -i "readonly"
```
EXPECT: true

## Step 9 — VULNERABILITY SCAN
```bash
trivy image my-go-app:1
```
EXPECT: 0 HIGH/CRITICAL

## Step 10 — NETWORK + VOLUME CHECK
```bash
docker inspect my-go-app:1 | grep -A 5 "Networks"
docker inspect my-go-app:1 | grep -A 5 "Mounts"
```
EXPECT: default bridge, no bind mounts

## Step 11 — LOGS
```bash
docker logs my-go-app
```
EXPECT: started message, no errors

## Step 12 — CLEAN
```bash
docker stop my-go-app && docker rm my-go-app
```

---

# PART 7: ERROR CATALOG

## BUILD ERRORS

### "no go.mod"
FIX: Wrong directory. `cd` to app folder.

### "go.mod requires go >= X.Y.Z"
FIX: Update FROM to match go.mod version.

### "no required module provides package"
FIX: `go mod tidy` then rebuild.

## RUNTIME ERRORS

### "connection refused"
FIX: Wrong port, check `-p` matches `EXPOSE`.

### "main: not found"
FIX: Binary name wrong in CMD.

### "x509: certificate signed by unknown authority"
FIX: Add `RUN apk --no-cache add ca-certificates`.

## SECURITY ERRORS

### Container running as root
FIX: Add `USER app` after creating non-root user.

### .env leaked in container
FIX: Add `.env` to `.dockerignore`.

---

# PART 8: SECURITY BEST PRACTICES

## 8.1 Non-Root User
```dockerfile
RUN addgroup -S app && adduser -S app -G app
USER app
```

## 8.2 Health Check
```dockerfile
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD wget -qO- http://localhost:PORT/health || exit 1
```

## 8.3 Static Binary
```dockerfile
RUN CGO_ENABLED=0 go build -o main .
```

## 8.4 Vulnerability Scanning
```bash
trivy image my-go-app:1
```

## 8.5 Multi-Stage Build
Builder stage: Go compiler (~800MB)
Runtime stage: Binary only (~5MB)

---

# QUICK REFERENCE

| Feature | Go |
|---|---|
| Language | Go 1.22 |
| Framework | Gin / stdlib |
| Build | `go build -o main .` |
| Binary | `./main` |
| Port | Grep `router.Run` |
| HTTPS | Grep `tls\|https\|azure` |
| CGO | Grep `cgo\|sqlite\|mattn` |
| Security | USER app + HEALTHCHECK |
| Image size | ~5-10MB |

---

**Reconnaissance First, Then Build, Then Verify!**
**Production-Grade Always. From First Principles. Professional Hardening.**
