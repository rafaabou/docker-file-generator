# JAVA DOCKER GUIDE — ALL IN ONE

# PART 1: RECON (see DETECTIVE.md)
1. pom.xml=maven / build.gradle=gradle (+wrapper pins the tool).
2. Java N (compiler/target) → temurin JRE N runner.
3. Wrapper present → build with it.
4. Jar path: target/*.jar (maven) / build/libs/*boot*.jar (gradle);
   Quarkus = whole quarkus-app/ dir; Micronaut = *-all.jar.
5. server.port or 8080 → EXPOSE (PEN = Tomcat/Netty log line).
6. /actuator/health needs actuator dep, else real path or skip.
7. ${VAR:default} config → -e flags; SPRING_PROFILES_ACTIVE picks file.
8. JAVA_OPTS MaxRAMPercentage=75 (JVM must respect the box!).
9. Framework decides jar layout + health path (spring/quarkus/micronaut/ktor).
10. Tests on host (mvnw/gradlew test); image ships -DskipTests/-x test output.

# PART 2: TEMPLATES
- SPRING-MAVEN-DOCKERFILE: maven builder (offline layer) → temurin JRE,
  app.jar, JAVA_OPTS, tini, 30s grace, actuator health.
- SPRING-GRADLE-DOCKERFILE: gradle builder (--no-daemon) → same runner;
  fat jar only (bootJar/shadow); Gradle cache never travels.

# PART 3: DOCKERIGNORE — target/, build/, jars, IDE; KEEP manifests+wrappers.
# PART 4: VERIFY (12 steps) — slow start is normal; prove UP + port + no-JDK + memory.
# PART 5: ERRORS — offline order, JDK mismatch, thin jar, quarkus dir,
# OOM 137 (MaxRAM), actuator 404, short grace vs slow start, port trio.
