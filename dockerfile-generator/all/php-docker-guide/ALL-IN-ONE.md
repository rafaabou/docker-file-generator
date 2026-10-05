# PHP DOCKER GUIDE — ALL IN ONE
# RECON: laravel/symfony → php version + EVERY ext- → lockfile → fpm vs
# octane shape → 8080 edge port → /up (11+) or mapped → APP_KEY/SECRET via
# -e (NEVER baked!) → storage writables chown → composer stays in builder →
# phpunit outside.
# TEMPLATES: LARAVEL-DOCKERFILE (composer:2 vendor stage, ext-install,
# artisan caches, /up health, serve CMD), SYMFONY-DOCKERFILE (warmup,
# php-fpm CMD, APP_ENV=prod).
# IGNORE: vendor/, storage guts, tests, real .env (history keeps secrets!).
# VERIFY: 12 steps + no-composer + no-phpunit + writables-touch + history scan.
# ERRORS: missing ext (runtime fatal!), platform mismatch, APP_KEY missing,
# EACCES storage, /up 404 pre-11, fpm-vs-edge port confusion, baked secrets.
