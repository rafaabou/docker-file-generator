# PYTHON APPLICATION DETECTIVE — 4 Reconnaissance Steps (Run in ANY Python app folder)

## Step 1 — Application Type (FastAPI / Flask / Django?)
```bash
grep -rn "FastAPI\|Flask\|Django" --include="*.py" . | head -5
```
- `FastAPI(...)` found = application type FASTAPI, web server = `uvicorn`
- `Flask(...)` found = application type FLASK, web server = `gunicorn`
- `Django` found = application type DJANGO, web server = `gunicorn`
- NOTHING found = not a Python web application, stop here

## Step 2 — Package Manager + Web Server Package (look before you guess)
```bash
ls uv.lock poetry.lock Pipfile.lock pdm.lock requirements.txt pyproject.toml 2>/dev/null
grep -n "uvicorn\|gunicorn\|ddtrace\|flask\|fastapi\|django" requirements.txt pyproject.toml Pipfile 2>/dev/null
```
- Manager precedence (same idea as Node pnpm > yarn > npm):
  `uv.lock` (uv sync) > `poetry.lock` / `[tool.poetry]` (poetry install) >
  `Pipfile.lock` (pipenv) > `pdm.lock` (pdm) > `requirements*.txt` (pip) >
  `pyproject.toml` (pip)
- The generator prints `[PASS] Package manager: <mgr>` — if it says `pip`
  but you see `uv.lock` in `ls`, the script is outdated, stop and update it
- Confirms web server package exists in dependency list
- `ddtrace` present = APM tracer available (production keeps, development drops)

## Step 3 — Module + Application Object (module:app name)
```bash
ls *.py
grep -n "= FastAPI\|= Flask" *.py
```
- Module file name minus `.py` = first part (`main.py` -> `main`)
- Left side of `=` = second part (`app = FastAPI` -> `app`)
- Join with `:` = `main:app` (FASTAPI/FLASK)
- Django: `grep "wsgi\|asgi" *.py` -> `wsgi:application` or `asgi:application`

## Step 4 — Port Number
```bash
grep -rn "5001\|5000\|8000\|8080\|3000\|PORT" --include="*.py" --include="*.http" --include="*.md" --include="Dockerfile" . | head -10
curl -s localhost:YOUR_PORT/health
```
- Port number NEVER lives in `main.py` for FastAPI/Flask (this is normal!)
- Lives in Dockerfile, test files, README, docker-compose.yml
- If NOTHING found = YOU choose: FastAPI `8000`, Flask `5000`, Django `8000`
- Must use SAME number in: `EXPOSE` + `--port` + `-p` at runtime

## Production Rules (no reconnaissance needed)
- `0.0.0.0` = bind all interfaces (Docker ALWAYS, never `127.0.0.1` in container)
- `127.0.0.1` = bind localhost only (local PC OK, Docker BROKEN)
- `EXPOSE` = documentation only, does NOT publish port (port publishing = `-p` at runtime)
- `.dockerignore` = minimal image (secrets `.env` NEVER in image, pass `-e` at runtime)
- `tests/` = KEEP in git (test suite memory), OUT of container (test suite runs outside + CI)
- `--no-cache-dir` = no pip cache in image, minimal size
- `["..."]` exec form = direct process, clean signal handling (never string form in production)
