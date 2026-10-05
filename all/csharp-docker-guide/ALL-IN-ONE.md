# C# DOCKER GUIDE — ALL IN ONE
# RECON: csproj/sln/global.json → SDK vs runtime tags (runner NEVER sdk) →
# publish profile (framework DLL vs self-contained binary) → EXACT dll name →
# 8080 + ASPNETCORE_URLS (5000/5001 are DEV!) → MapHealthChecks or mapped →
# appsettings layers (env __ wins) → drop UseHttpsRedirection in boxes →
# same publish outside → ICU decision.
# TEMPLATE: ASPNET-DOCKERFILE (restore-per-project cache, identical publish,
# aspnet runner + curl/tini, URLS+diagnostics ENV, guest, health, tini+dotnet DLL).
# IGNORE: bin/, obj/, dev settings, secrets; KEEP cards+sln+global.json.
# VERIFY: 12 steps + no-loop + globalization spot-check + no-SDK proof.
# ERRORS: SDK mismatch, sln restore paths, config drift, DLL name, https loop,
# dev-port confusion, ICU, diagnostics port.
