# SCALA DOCKER GUIDE — ALL IN ONE
# RECON: build.sbt (+pinned sbt version) → mainClass (SET it — honest TODO
# otherwise!) → scala/JDK era → packaging flow (Play dist / packager stage /
# plain package) → Play 9000 (+artery 25520
# if Akka!) + mapped health → play secret -e → JAVA_OPTS → framework
# (play vs plain) → sbt test → eviction check.
# TEMPLATES: PLAY-DOCKERFILE (9000, secret -e), PLAIN-SBT-DOCKERFILE
# (-cp + exact Main, artery note).
# IGNORE: target/, project/target/; KEEP build files + src/.
# VERIFY: 12 JVM steps + jar-tf Main + secret-scan.
# ERRORS: thin jar, sbt version, era mismatch, offline Ivy, evictions,
# missing Main, 9000-vs-8080, secret, missed artery port, OOM, grace.
