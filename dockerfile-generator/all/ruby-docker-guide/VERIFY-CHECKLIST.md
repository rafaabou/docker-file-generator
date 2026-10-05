# VERIFY CHECKLIST — Ruby (12 steps)
## 1 BUILD `docker build -t my-ruby-app:1 .` (green; precompile ran for Rails).
## 2 RUN `-p 3000:3000` (+ `-e RAILS_MASTER_KEY=...` for Rails!) stays up.
## 3 HEALTH `curl localhost:3000/up` (Rails 7.1+) or mapped path.
## 4 LOGS (`Listening on` = PEN; `Missing encryption key` = add -e key).
## 5 TESTS `bundle exec rspec` outside.
## 6 NO DEV GEMS (`gem list | grep rspec` → empty in box).
## 7 LAYOUT (`ls /app` = code + public/assets, no .git).
## 8 NON-ROOT. ## 9 SIZE (~200-300MB alpine).
## 10 POLITE STOP (tini). ## 11 SCAN (trivy).
## 12 CLEAN. PLUS: `grep -r master.key` in image build context = NEVER (secret scan).
