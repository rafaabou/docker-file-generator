# ERROR CATALOG — Kotlin
## BUILD: thin jar shipped (wanted shadowJar/bootJar fat jar — `jar tf` check);
## jvmTarget vs runner JDK mismatch (Step 2); gradlew without +x (`chmod +x gradlew`).
## RUNTIME: same JVM trio as Java (OOM 137→MaxRAM, slow start→grace 30s+,
## port trio must agree). Ktor: no actuator — 404 means HEALTHCHECK points
## at an unmapped path; map it in code or delete the block.
