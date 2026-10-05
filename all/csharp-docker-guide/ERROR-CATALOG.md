# ERROR CATALOG — C#
## BUILD: SDK mismatch (global.json 8.x vs builder :9.0 → align tags);
## restore per-project paths wrong in multi-proj sln (keep folder structure
## for restore, flatten only if single csproj); publish config drift (Dockerfile
## runs a DIFFERENT configuration than proven outside — keep identical).
## RUNTIME: DLL name wrong ("Failed to load App.dll" → Step 4 EXACT name);
## https redirect loop (UseHttpsRedirection + no cert → remove in boxes);
## 5000/5001 confusion (DEV ports! boxes use 8080 + ASPNETCORE_URLS);
## ICU formatting wrong on alpine (invariant default → icu-libs or document);
## diagnostics port exposed (DOTNET_EnableDiagnostics=0 in template).
