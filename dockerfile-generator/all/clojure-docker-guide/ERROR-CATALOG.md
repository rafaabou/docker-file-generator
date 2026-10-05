# ERROR CATALOG — Clojure (full)
## BUILD: :main missing (uberjar OK but CMD unknown → set :main+:aot, Step 2);
## SNAPSHOT drift (nightly changes → pin releases, Step 10); lein deps network
## (Clojars/Maven Central first build); tools.build alias missing (:build alias
## absent → DEPS-EDN template fails — add it first!); dev profile leak (nrepl in
## jar → jar-tf check, Step 6).
## RUNTIME: wrong jar (plain vs standalone — standalone ONLY, jar-tf proof);
## 3000-vs-8080 (Ring is 3000!); environ missing (DATABASE_URL via -e, Step 5);
## AOT-less slow boot killed by short grace (60s start-period when no :aot,
## Step 8!); OOM 137 (heavy boot + MaxRAM trio, Step 7).
