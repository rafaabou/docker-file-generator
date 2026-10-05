# PHP DOCKER DETECTIVE — 10 Steps for ANY PHP Application

## Step 1 — Framework

```bash
grep -E '"(laravel/framework|symfony/framework-bundle|slim/slim|cakephp/cakephp)"' composer.json | head -3
```

- laravel → LARAVEL template (artisan, APP_KEY, octane?).
- symfony → SYMFONY template (console, APP_SECRET).
- slim/plain → fpm + hand-mapped entry.

---

## Step 2 — PHP Version + Extensions

```bash
grep -A 3 '"require"' composer.json | grep -E "php\"|ext-" | head -8
```

- `"php": "^8.3"` → `FROM php:8.3-fpm-alpine`.
- `ext-pdo_mysql`, `ext-redis`, `ext-zip`... → EACH becomes a
  `docker-php-ext-install` / `pecl install` line. Miss one = fatal
  "undefined function" at runtime. List them ALL.

---

## Step 3 — Lockfile (receipt)

```bash
ls composer.lock
```

- Present → `COPY composer.json composer.lock ./` +
  `composer install --no-dev --optimize-autoloader`.
- `--no-dev` = phpunit stays home (toolbox rule).

---

## Step 4 — Server Shape (fpm vs apache vs octane)

```bash
ls public/index.php artisan bin/console 2>/dev/null; grep -E "octane|swoole|frankenphp" composer.json | head -3
```

- artisan + public/ → Laravel (fpm + nginx, or octane/roadrunner).
- bin/console → Symfony (fpm + nginx).
- Octane/Swoole/FrankenPHP → LONG-RUNNING server (own port! own template
  branch — ask, don't guess).

---

## Step 5 — Port

```bash
grep -rn "listen\|APP_PORT\|PORT" nginx.conf docker-compose*.yml .env.example 2>/dev/null | head -5
```

- Classic fpm+nginx: nginx listens **8080** (PENCIL until tested).
- Octane/swoole: port in code/start command (PEN hunt in Step 4 files).

---

## Step 6 — Health

```bash
grep -rn "health\|/ping\|/up" routes/ config/ public/ 2>/dev/null | head -5
```

- Laravel 11+: built-in `/up`. Else hand-mapped or skip.

---

## Step 7 — Secrets (THE PHP trap)

```bash
grep -E "APP_KEY|APP_SECRET|DB_PASSWORD" .env.example 2>/dev/null | head -8
```

- Laravel `APP_KEY` / Symfony `APP_SECRET` via `-e` at runtime.
- NEVER bake, NEVER commit real `.env` (image layers keep history!).

---

## Step 8 — Storage Writables (Laravel)

```bash
ls -d storage bootstrap/cache 2>/dev/null
```

- Laravel WRITES here (logs, views cache, sessions) → as app user
  these must be writable: `chown` in build + (prod) VOLUME or tmpfs.

---

## Step 9 — Composer Itself (builder only!)

- Composer NEVER ships in the travel box. Multi-stage:
  `COPY --from=composer:2 /usr/bin/composer /usr/bin/composer`
  in builder, or install-then-forget. Runtime has zero composer.

---

## Step 10 — Tests

```bash
./vendor/bin/phpunit 2>&1 | tail -3
```

- Green outside = version proven. phpunit is dev → `--no-dev` drops it.
