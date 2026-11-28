# CLOJURE DOCKER GUIDE — ALL IN ONE
# RECON: project.clj vs deps.edn (+bb.edn = not-a-server) → :main+:aot
# (SET them — honest rule!) → EXACT standalone jar path (ls-proof!) →
# Ring 3000 (Jetty log) + mapped health → environ -e → dev-profile check →
# JAVA_OPTS (heavy boot!) → AOT vs no-AOT grace decision → tests →
# SNAPSHOT pinning.
# TEMPLATES: LEIN-DOCKERFILE (uberjar), DEPS-EDN-DOCKERFILE (:build alias!).
# IGNORE: target/, classes/; KEEP cards + src/ + resources/.
# VERIFY: 12 JVM steps + jar-tf (no nrepl!) + AOT-grace match.
# ERRORS: missing :main, SNAPSHOT drift, wrong jar, 3000-vs-8080, environ -e,
# dev leak, AOT grace, OOM.
