# KOTLIN DOCKER GUIDE — ALL IN ONE
# JVM family: 80% = java guide. Kotlin-only below.
# RECON: gradle.kts + wrapper → jvmTarget→JRE → shadowJar/bootJar fat jar
# → ktor.conf/server.port → hand-mapped health (no actuator!) → getenv →
# JAVA_OPTS → ktor/spring → gradlew test.
# TEMPLATE: KTOR-DOCKERFILE (shadowJar *-all.jar; Spring-Kotlin = java SPRING-GRADLE).
# IGNORE: build/, jars, IDE; KEEP manifests+wrapper.
# VERIFY: 12 steps; Ktor log `Responding at` = PEN; 404 health = fix-or-drop.
# ERRORS: thin jar, JDK mismatch, gradlew +x, OOM 137, slow-start grace, Ktor 404.
