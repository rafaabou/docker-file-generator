# VERIFY CHECKLIST — C# (12 steps)
## 1 BUILD `docker build -t my-cs-app:1 .` (same publish as outside).
## 2 RUN `-p 8080:8080` stays up.
## 3 HEALTH `curl localhost:8080/health` (MapHealthChecks) or mapped.
## 4 LOGS (`Now listening on ...:8080` = PEN; NOT 5000/5001).
## 5 PUBLISH OUTSIDE (Step 9 command green).
## 6 NO SDK (`dotnet --list-sdks` → empty in box; aspnet runner only).
## 7 LAYOUT (`ls /app` = DLLs + wwwroot, no .cs source).
## 8 NON-ROOT. ## 9 SIZE (~200MB aspnet; self-contained bigger file, smaller base).
## 10 POLITE STOP. ## 11 SCAN. ## 12 CLEAN.
## PLUS: no https loop (`curl -v` shows no 307 spiral); globalization spot-check
## (format one date/number if Step 10 applied).
