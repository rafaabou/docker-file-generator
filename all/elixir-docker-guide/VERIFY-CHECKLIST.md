# VERIFY CHECKLIST — Elixir (12 steps)
## 1 BUILD (green; release assembled in _build/prod/rel).
## 2 RUN `-p 4000:4000` + ALL Step-7 `-e` vars (else NAMED boot crash).
## 3 HEALTH `curl localhost:4000/health` or mapped path.
## 4 LOGS (`Serving on` / release boot lines = PEN; fetch_env! names = missing -e).
## 5 DEPS OUTSIDE (Step 10 green).
## 6 NO TOOLCHAIN (`which mix` → CLEAN; alpine+ERTS only).
## 7 LAYOUT (`ls /app` = bin/ lib/ releases/ — release tree, no lib/*.ex sources... note: lib/ here is COMPILED beams dir of release).
## 8 NON-ROOT. ## 9 SIZE (~100-150MB).
## 10 POLITE STOP. ## 11 SCAN. ## 12 CLEAN.
## PLUS: MIX_ENV frozen check (`bin/app eval ':ok'` works offline = prod release sane).
