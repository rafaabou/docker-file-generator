# ERROR CATALOG — Elixir
## BUILD: OTP mismatch (builder otp-26 vs lockfile otp-25 artifacts →
## align tags, Step 2); MIX_ENV forgotten (dev release shipped → template
## ENV is load-bearing, Step 4); old assets need node (assets/package.json
## exists → builder needs node+npm, Step 8); hex/rebar prompts hang build
## (--force flags in template, never interactive).
## RUNTIME: fetch_env! boot crash (NAMED variable missing → add -e, Step 7 —
## loudest, easiest error in Elixir); migrations never ran (no migrate in
## start path → empty tables, Step 9 pattern); 4000 vs 80/443 confusion
## (release listens 4000, TLS terminates at ingress); SECRET_KEY_BASE missing
## (signing breaks sessions → -e, never baked); ERTS missing libs on slim
## (libstdc++/openssl/ncurses in template — remove ONLY if proven unused).
