# ERROR CATALOG — Ruby
## BUILD: native gem fails (need build-base + db-dev per Step 8);
## lock drift (`bundle lock --local` re-sync on host, rebuild);
## precompile without dummy key (SECRET_KEY_BASE_DUMMY=1 is build-only!).
## RUNTIME: missing master key (no master.key in image BY DESIGN →
## -e RAILS_MASTER_KEY, else "Missing encryption key" crash);
## 3000-vs-4567 mix-up (Puma vs Sinatra defaults — Step 5 decides);
## /up 404 on Rails <7.1 (map health or delete block);
## EACCES as app (tmp/ + log/ must be writable → chown them or env paths; client shape gets NO VOLUME).
