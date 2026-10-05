# ELIXIR DOCKER GUIDE — ALL IN ONE
# RECON: mix.exs/lock (+asdf pins) → OTP-matched tags → release config?
# → MIX_ENV=prod FROZEN at build → 4000 (Serving log) → health route →
# runtime.exs fetch_env! = -e list → assets.deploy (node? if old) →
# migrate-at-boot pattern → deps.get outside.
# TEMPLATE: PHOENIX-DOCKERFILE (hex/rebar forced, deps-compile layering,
# release assemble, alpine+ERTS-libs runner, guest, bin/app start).
# IGNORE: _build/, deps/, tests, compiled assets; KEEP mix files+config+lib+migrations.
# VERIFY: 12 steps + no-toolchain + frozen-env sanity.
# ERRORS: OTP mismatch, missing MIX_ENV, old-assets node, fetch_env! crash
# (named!), unmigrated DB, port confusion, missing SECRET_KEY_BASE, ERTS libs.
