# ERROR CATALOG — Common Errors + Fixes

## BUILD ERRORS (docker build)

### "no such file: Dockerfile"
FIX: Wrong directory. `cd` to application folder first.
PROOF: `ls` should show Dockerfile + main.go + go.mod

### "no go.mod"
FIX: Wrong directory, or Go project not initialized.
PROOF: `ls go.mod` must exist. If not: `go mod init module-name`

### "go.mod requires go >= X.Y.Z"
FIX: Go version in go.mod is newer than Docker image.
PROOF: Check `grep "^go " go.mod`, update FROM to match.

### "no required module provides package"
FIX: Missing dependency.
PROOF: `go mod tidy` downloads all dependencies, then rebuild.

### "cannot find package"
FIX: Import path wrong or dependency not downloaded.
PROOF: Check `go.mod` for the package, run `go mod download`.

## RUNTIME ERRORS (docker run / curl)

### "connection refused" on curl localhost:3001
FIX 1: Wrong port, verify `-p` matches `EXPOSE` + code
FIX 2: Container crashed, check: `docker logs my-go-app`
FIX 3: App binds to 127.0.0.1, use 0.0.0.0 in code

### "main: not found"
FIX 1: Binary name wrong in CMD (check `go build -o NAME`)
FIX 2: Binary not in root directory (check `COPY --from=builder` path)
FIX 3: CMD holds a literal `${BINARY}` — the generator scanned itself (bug-045:
a script copy inside the project self-matched). Regenerate with the fixed
script run from outside the project dir.

### "address already in use"
FIX: Another container uses same port. Stop it: `docker stop OLD-NAME`

### "permission denied"
FIX: Running as root but binary has wrong permissions.
FIX: Ensure `USER app` is set and binary is executable.

### "x509: certificate signed by unknown authority"
FIX: Missing ca-certificates in runtime image.
FIX: Add `RUN apk --no-cache add ca-certificates` to Dockerfile.

### "no such host"
FIX: DNS resolution failed for external service.
FIX: Check network configuration, ensure container has internet access.

## SECURITY ERRORS

### .env leaked in container
FIX: Add `.env` to `.dockerignore`
URGENT: Rotate keys immediately if ever committed to version control

### Container running as root
FIX: Add `USER app` after creating non-root user
FIX: Verify: `docker exec my-go-app id` should show uid=1000

## CACHE ERRORS

### Rebuilds download dependencies every time
FIX: COPY order incorrect (dependencies must be BEFORE source code)
RULE: `COPY go.mod go.sum ./` -> `RUN go mod download` -> `COPY . .`

### Binary is huge (50MB+)
FIX: Missing `CGO_ENABLED=0` or has debug symbols
FIX: Add `-ldflags "-s -w"` to strip debug info
