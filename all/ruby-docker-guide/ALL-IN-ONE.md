# RUBY DOCKER GUIDE — ALL IN ONE
# RECON: rails/sinatra → ruby version → lockfile → bundle groups (skip dev/test)
# → puma 3000 vs sinatra 4567 (PEN = Listening log) → /up (7.1+) or mapped →
# master key via -e (NEVER baked!) → native gems need build-base → precompile
# with DUMMY key → rspec outside.
# TEMPLATES: RAILS-DOCKERFILE (bundle+precompile, /up health, puma CMD),
# SINATRA-DOCKERFILE (4567! rackup 0.0.0.0, mapped health).
# IGNORE: tests, tmp/, log/, compiled assets; master.key must not exist, period.
# VERIFY: 12 steps + secret-scan (master.key nowhere).
# ERRORS: native build tools, lock drift, dummy-vs-real key, 3000/4567 mix-up,
# /up 404 pre-7.1, EACCES tmp/log as app user.
