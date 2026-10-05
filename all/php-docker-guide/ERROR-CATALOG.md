# ERROR CATALOG — PHP
## BUILD: missing ext- (fatal "Call to undefined function pdo..." at RUNTIME,
## not build — cross-check EVERY ext- in composer.json vs install lines);
## composer platform mismatch (lock made on php8.4, builder php8.3 →
## align builder tag with Step 2); scripts running at install (use --no-scripts,
## warmup happens explicitly later).
## RUNTIME: APP_KEY missing (Laravel "No application encryption key" →
## -e APP_KEY, never baked); EACCES storage/ (chown + writable mount);
## 404 on /up pre-Laravel-11 (fix path or delete); fpm 9000 vs nginx 8080
## confusion (EXPOSE documents the EDGE port, not fpm's); real .env baked
## (rebuild WITHOUT it — layers keep history, rotate the secrets!).
