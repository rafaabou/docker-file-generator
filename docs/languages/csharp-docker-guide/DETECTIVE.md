# C# DOCKER DETECTIVE — 10 Steps for ANY .NET Application

## Step 1 — Project Files (csproj/sln/global.json)

```bash
ls *.csproj *.sln global.json 2>/dev/null
```

- `*.csproj` = the card (one per app). `*.sln` = multi-app desk.
- `global.json` → pins the SDK (`8.0.100`) → builder tag MUST match.

---

## Step 2 — SDK vs Runtime Version

```bash
grep -E "TargetFramework|LangVersion" *.csproj | head -5; cat global.json 2>/dev/null
```

- `net8.0` → builder `sdk:8.0`, runner `aspnet:8.0` (web) or
  `aspnet:8.0` runner for web AND worker (framework DLL always needs aspnet). `net9.0` → `:9.0` tags.
- Runner is NEVER sdk (GBs of compiler must not ship).

---

## Step 3 — Publish Profile (THE C# question)

```bash
grep -E "PublishSingleFile|SelfContained|RuntimeIdentifier" *.csproj *.pubxml 2>/dev/null | head -5
```

- Framework-dependent (default): needs the aspnet/runtime image,
  start with `dotnet App.dll`.
- Self-contained + single-file: runs on `runtime-deps` (or distroless),
  start with `./App`. Bigger file, smaller image.

---

## Step 4 — DLL Name (what gets published)

```bash
grep -E "AssemblyName" *.csproj | head -2; ls *.csproj
```

- Default = csproj filename (`WebApp.csproj` → `WebApp.dll`).
- What you use: `ENTRYPOINT ["dotnet", "WebApp.dll"]` (exact name!).

---

## Step 5 — Port

```bash
grep -rn "ASPNETCORE_URLS\|UseUrls\|:8080\|:5000\|:5001" appsettings*.json Program.cs Properties/launchSettings.json 2>/dev/null | head -5
```

- .NET 8 default inside boxes: **8080** (5000/5001 are DEV-only!).
- `ASPNETCORE_URLS=http://+:8080` forces it regardless of profiles.
- What you use: `EXPOSE 8080` + the ENV below (PENCIL until log).

---

## Step 6 — Health

```bash
grep -rn "MapHealthChecks\|/health\|/ping" Program.cs Controllers/ 2>/dev/null | head -5
```

- `MapHealthChecks("/health")` = built-in (needs
  `Microsoft.Extensions.Diagnostics.HealthChecks` package).
- Else hand-mapped or skip.

---

## Step 7 — Settings (appsettings layers)

```bash
ls appsettings*.json; grep -rhoP '"[A-Z_]+__[A-Z_]+"' appsettings*.json 2>/dev/null | sort -u | head -10
```

- Layers: `appsettings.json` < `.Development` < `.Production` <
  ENV VARS (`__` = `:` nesting!). Env always wins → `-e` flags.
- Connection strings via `-e ConnectionStrings__Default=...`, never baked.

---

## Step 8 — HTTPS Dev Cert (THE C# trap)

```bash
grep -rn "UseHttpsRedirection\|https" Program.cs appsettings.json 2>/dev/null | head -5
```

- `UseHttpsRedirection` + NO cert in box = redirect LOOP (http→https→http...).
- FIX: remove the middleware in containers OR mount a real cert.
  Default template below assumes plain HTTP behind TLS-terminating ingress.

---

## Step 9 — Publish Command (reproducible)

```bash
dotnet publish -c Release -o /tmp/probe --nologo -v q 2>&1 | tail -2
```

- Green outside = SDK + workload proven. The Dockerfile runs the
  SAME command (never a different configuration!).

---

## Step 10 — Culture/ICU (globalization trap)

```bash
grep -rn "Globalization\|InvariantGlobalization\|CultureInfo\|ToString(\"C\")" *.csproj Program.cs 2>/dev/null | head -5
```

- Alpine runs INVARIANT globalization by default (no ICU) → dates/
  currencies format wrong. FIX: `ENV DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=0`
  + install `icu-libs`, OR keep invariant=1 deliberately (document it!).
