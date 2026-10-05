# ERROR CATALOG — Scala (full)
## BUILD: wrong packaging flow (dist zip vs stage dir vs package jar —
## Step 4 picks by card); sbt launcher vs project version (project/build.properties pins it —
## builder must respect it); scala/JDK era (2.12 on JDK 17 = bytecode pain →
## Step 3 runner choice); offline Ivy (needs network first build); eviction
## conflicts (sbt evicted on host FIRST, Step 10).
## RUNTIME: missing mainClass (honest TODO — set it, rebuild, Step 2);
## 9000-vs-8080 (Play is 9000!); play secret missing (crypto errors → -e key,
## Step 6); artery port missed (Akka 25520 not EXPOSEd/mapped → cluster split!);
## OOM 137 (MaxRAM trio, Step 7); slow start vs short grace (30s+ start-period).
