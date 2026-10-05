# VERIFY CHECKLIST — PHP (12 steps)
## 1 BUILD `docker build -t my-php-app:1 .` (green; ext list complete).
## 2 RUN `-p 8080:8080` + `-e APP_KEY=...` (Laravel) stays up.
## 3 HEALTH `curl localhost:8080/up` (11+) or mapped path.
## 4 LOGS (Laravel `...started`, no key errors = PEN).
## 5 TESTS `./vendor/bin/phpunit` outside.
## 6 NO COMPOSER (`which composer` → CLEAN in runtime box).
## 7 NO DEV (`ls vendor/phpunit` → empty).
## 8 NON-ROOT. ## 9 WRITABLES (touch storage/test as app user works).
## 10 POLITE STOP. ## 11 SCAN (trivy).
## 12 CLEAN. PLUS: `.env` real secrets NOWHERE in image history
## (`docker history` must show no secret ENV).
