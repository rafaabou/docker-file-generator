# Getting started from zero

This page is for someone who has never built a container before. No prior
DevOps, DevSecOps or Docker knowledge is assumed. If you already know the
basics, go straight to the [USER-GUIDE.md](../USER-GUIDE.md).

## The problem this tool solves

To run an application on another machine, you normally have to describe its
environment: operating system, language version, installed packages, copied
source files, startup command and health check. Docker reads that description
from a text file called a `Dockerfile`. Writing it correctly for every language
is repetitive and easy to get wrong.

Docker File Generator looks at your project files, works out the language and
writes the Dockerfile for you. It then checks that the result matches what it
detected.

## Three terms in plain language

| Term | Plain meaning |
| --- | --- |
| DevOps | A way of working where developers and operations engineers share the same automated build and deployment steps instead of handing work to each other. |
| DevSecOps | DevOps with security checks built into those steps: run as a non-root user, pin dependency versions, keep images small and scan for problems. |
| Docker | A tool that packages an application and everything it needs into an **image**, then runs that image as a **container**. |

Other words you will see:

- **Image** — a read-only blueprint of your application and its environment.
- **Container** — a running instance of an image, isolated from the host.
- **Registry** — a store of ready-made base images, such as Docker Hub.
- **`.dockerignore`** — the list of local files Docker must *not* copy into the
  build; keeping secrets and build caches out is a basic security habit.
- **Compose** — a companion tool that starts several containers together, for
  example your app and a database.

## What the tool writes

The two Dockerfile names describe **how the application enters the image**, not
two versions of the same file:

| Output | How it works | When to use it |
| --- | --- | --- |
| `Dockerfile` | Multi-stage build from source: install the language toolchain, copy the project, install dependencies and build, then copy only the finished artifact into a small runtime image. | Development, CI, and any project that has not published a package. It works from the repository alone. |
| `Dockerfile.release` | Installs an already released package from a registry (PyPI, npm, Maven Central, crates.io, …) into a slim runtime image. Source code is not copied or compiled. | Production images where the exact version is published. Smaller and faster, but it depends on that release existing. |

Both follow the same runtime conventions where the language supports them: a
non-root `app` user, a declared port, a health check and an explicit startup
command. The tool writes `Dockerfile.release` only for targets with a reliable
package registry; the remaining targets receive `Dockerfile` only. Matching
`.dockerignore` files keep secrets and build caches out of the build context,
and `--compose` adds a `compose.yaml` for the app plus its backing services.

```bash
docker build -f Dockerfile -t myapp:dev .   # from source
docker build -f Dockerfile.release -t myapp:prod .  # from a published package
```

If a project has no published package, use `Dockerfile`. Move to
`Dockerfile.release` when you want a smaller, faster production image and the release
is available.

## Install the prerequisites

You need a shell, Python 3.10 or newer, and Docker if you want to build and
run the generated images. Check them:

```bash
bash --version
python3 --version
docker --version
docker run hello-world
```

`docker run hello-world` downloads a tiny test image and prints a message. If
it works, Docker is ready. On Linux you may need to add your user to the
`docker` group or use `sudo`; follow your distribution's Docker installation
guide.

For stronger security checks, also install
[hadolint](https://github.com/hadolint/hadolint) (a Dockerfile linter) and
[shellcheck](https://www.shellcheck.net/) (a shell-script linter). They are
optional: generation works without them, and those checks are skipped.

## Your first Dockerfile in five commands

Use a tiny Python app as the example:

```bash
mkdir -p ~/first-app && cd ~/first-app
printf 'flask==3.0.3\n' > requirements.txt
cat > main.py <<'EOF'
from flask import Flask

app = Flask(__name__)


@app.get("/")
def home():
    return "hello from a container"


@app.get("/health")
def health():
    return "ok"
EOF
```

Point the generator at that directory:

```bash
bash /path/to/docker-file-generator/create-dockerfile.sh . --no-dockerfile-2 --fast
```

Read what it produced (the Python CLI needs to know where the tool lives):

```bash
less Dockerfile               # q to quit
PYTHONPATH=/path/to/docker-file-generator python3 -m docker_file_generator explain defaults.port .
```

Build and run the image. Flask uses port `5000` here:

```bash
docker build -t first-app:1 -f Dockerfile .
docker run --rm -p 5000:5000 first-app:1
```

Open <http://localhost:5000> in a browser. Use `Ctrl+C` in the terminal to stop
the container.

## How to read a generated Dockerfile

A Dockerfile is a list of instructions. The ones you will see most often:

| Instruction | What it does |
| --- | --- |
| `FROM` | Chooses the starting image, for example `python:3.12-alpine`. Alpine means a smaller, lower-surface image. |
| `WORKDIR` | Sets the folder inside the image where later commands run. |
| `COPY` | Copies files from your project into the image. |
| `RUN` | Executes a command while building, usually to install dependencies. |
| `USER` | Switches to a non-root user. Running as root inside a container is a common security mistake. |
| `EXPOSE` | Documents the port the app listens on. |
| `HEALTHCHECK` | Tells Docker how to ask the app "are you still healthy?". |
| `CMD` | The command Docker runs when the container starts. |

Dependency files are copied *before* the rest of the source so Docker can reuse
a cached layer when only application code changes. That makes rebuilds faster.

## Common next steps

```bash
# Preview without writing any file
bash /path/to/docker-file-generator/create-dockerfile.sh . --dry-run --no-dockerfile-2

# Also write a Compose file for local development
bash /path/to/docker-file-generator/create-dockerfile.sh . --compose --no-dockerfile-2 --fast

# Change the port without editing the generated file
PORT=9000 bash /path/to/docker-file-generator/create-dockerfile.sh . --no-dockerfile-2 --fast

# Persist those choices in a project file
PYTHONPATH=/path/to/docker-file-generator python3 -m docker_file_generator init .
# edit dockerfile.yaml, then re-run the generator
```

Configuration is layered: built-in defaults, optional global defaults,
`dockerfile.conf` (older projects), `dockerfile.yaml`, environment variables,
then CLI flags. Later layers win. See
[docs/CONFIGURATION.md](CONFIGURATION.md) for every option.

## Choose your language

The generator detects the target from a marker file in your project. You do
not have to name the language yourself.

| Target | Marker file | Beginner-safe guide |
| --- | --- | --- |
| Python | `requirements.txt`, `pyproject.toml` | [Python](languages/python-docker-guide/ALL-IN-ONE.md) |
| Go | `go.mod` | [Go](languages/go-docker-guide/ALL-IN-ONE.md) |
| Node.js | `package.json`, `deno.json` | [Node.js](languages/node-docker-guide/ALL-IN-ONE.md) |
| Rust | `Cargo.toml` | [Rust](languages/rust-docker-guide/ALL-IN-ONE.md) |
| Java | `pom.xml`, `build.gradle` | [Java](languages/java-docker-guide/ALL-IN-ONE.md) |
| Kotlin | `build.gradle.kts` | [Kotlin](languages/kotlin-docker-guide/ALL-IN-ONE.md) |
| Ruby | `Gemfile` | [Ruby](languages/ruby-docker-guide/ALL-IN-ONE.md) |
| C# | `*.csproj`, `*.sln` | [C#](languages/csharp-docker-guide/ALL-IN-ONE.md) |
| PHP | `composer.json` | [PHP](languages/php-docker-guide/ALL-IN-ONE.md) |
| Swift | `Package.swift` | [Swift](languages/swift-docker-guide/ALL-IN-ONE.md) |
| Scala | `build.sbt` | [Scala](languages/scala-docker-guide/ALL-IN-ONE.md) |
| Elixir | `mix.exs` | [Elixir](languages/elixir-docker-guide/ALL-IN-ONE.md) |
| Clojure | `deps.edn`, `project.clj` | [Clojure](languages/clojure-docker-guide/ALL-IN-ONE.md) |
| Haskell | `*.cabal`, `stack.yaml` | [Haskell](languages/haskell-docker-guide/ALL-IN-ONE.md) |
| SPA (Vue, Vite, React-style) | `package.json` plus a Vite/Vue config | [Node.js / SPA](languages/node-docker-guide/ALL-IN-ONE.md) |

Each guide includes a worked Dockerfile, a `.dockerignore` template, an error
catalog and a verification checklist.

## When something goes wrong

1. Run the generator with `--dry-run --no-dockerfile-2` to see what it would do
   without writing files.
2. Run `PYTHONPATH=/path/to/docker-file-generator python3 -m docker_file_generator route .` to see which runtime would
   handle your project. `legacy` means the Bash renderer owns that mode; it is
   a valid result, not a failure.
3. Check the project's error catalog in the language guide linked above.
4. If a generated Dockerfile fails to build, run `hadolint Dockerfile` and
   read the message; it explains most common mistakes in plain English.

For every command, flag and configuration option, continue with
[USER-GUIDE.md](../USER-GUIDE.md).
