"""Coverage tests for the Java and JVM-family (Kotlin/Scala/Swift) renderers.

These tests drive the detect_*/render_* entry points directly against tmp_path
fixtures, pinning the branches the legacy bash renderer owns: wrapper handling,
packaging shapes, framework health routes, version files and rendered output.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from docker_file_generator.render.java_lang import (
    JAR_SELECT_GRADLE,
    _any_match,
    _first_match,
    _xml_value,
    detect_java,
    detects,
    gradle_version,
    java_major,
    render_java,
)
from docker_file_generator.render.jvm_lang import (
    SwiftFacts,
    detect_kotlin,
    detect_scala,
    detect_swift,
    detects_kotlin,
    detects_scala,
    detects_swift,
    render_kotlin,
    render_scala,
    render_swift,
    swift_image,
)
from docker_file_generator.render.postprocess import RenderOptions


def write(root: Path, name: str, text: str) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_lines(root: Path, name: str, lines: list[str]) -> None:
    write(root, name, "\n".join(lines) + "\n")


# ==========================================================================
# Java: detection helpers and version pinning
# ==========================================================================


def test_java_detects_markers(tmp_path: Path) -> None:
    assert detects(tmp_path) is False
    write(tmp_path, "pom.xml", "<project><artifactId>demo</artifactId></project>\n")
    assert detects(tmp_path) is True
    write(tmp_path, "build.gradle", "plugins { id 'java' }\n")
    assert detects(tmp_path) is True


def test_java_xml_value_helpers(tmp_path: Path) -> None:
    assert _xml_value("artifactId", tmp_path / "missing.xml") == ""
    write(tmp_path, "pom.xml", "<project><groupId>com.demo</groupId></project>\n")
    assert _xml_value("artifactId", tmp_path / "pom.xml") == ""


@pytest.mark.parametrize("raw,expected", [("21", "21"), ("17", "17"), ("11", "11")])
def test_java_major_from_dot_java_version(tmp_path: Path, raw: str, expected: str) -> None:
    write(tmp_path, ".java-version", raw + "\n")
    assert java_major(tmp_path) == expected


def test_java_major_from_tool_versions(tmp_path: Path) -> None:
    write(tmp_path, ".tool-versions", "java 17\nkotlin 1.9.0\n")
    assert java_major(tmp_path) == "17"


def test_java_major_defaults_to_21(tmp_path: Path) -> None:
    assert java_major(tmp_path) == "21"


def test_java_gradle_version_from_wrapper(tmp_path: Path) -> None:
    write(tmp_path, "gradle/wrapper/gradle-wrapper.properties", "distributionUrl=https://services.gradle.org/distributions/gradle-8.9-bin.zip\n")
    assert gradle_version(tmp_path) == "8.9"


def test_java_gradle_version_defaults_to_8_5(tmp_path: Path) -> None:
    assert gradle_version(tmp_path) == "8.5"


# ==========================================================================
# Java: detect_java — maven default (fat jar, guessed port/health)
# ==========================================================================


def test_java_detect_maven_defaults_and_render(tmp_path: Path) -> None:
    write(tmp_path, "pom.xml", "<project><artifactId>demo</artifactId></project>\n")
    facts = detect_java(tmp_path)
    assert facts.build_tool == "maven"
    assert facts.package == "demo"
    assert facts.port == "8080"
    assert facts.health_path == "/health"
    assert facts.health_guessed is True
    assert facts.guessed == ["port", "health"]
    assert facts.framework == "java"
    assert facts.mvn_cmd == "mvn"
    assert facts.mvn_chmod == ""
    assert facts.build_cmd == "mvn"
    assert facts.java_copy1 == "COPY pom.xml ."
    assert facts.java_offline == "RUN mvn dependency:go-offline"
    assert facts.java_copy2 == "COPY src ./src"
    assert "RUN mvn package -DskipTests" in facts.mvn_build
    assert facts.mvn_artifact == "COPY --from=builder /app/app.jar /app/app.jar"
    assert facts.run_cmd == 'CMD ["java", "-jar", "/app/app.jar"]'

    rendered = render_java(facts, tmp_path, RenderOptions(port="8080", health="/health", health_start="60s"))
    dockerfile = rendered.dockerfile_1
    assert "FROM maven:3.9-eclipse-temurin-21 AS builder" in dockerfile
    assert "WORKDIR /app" in dockerfile
    assert "COPY pom.xml ." in dockerfile
    assert "RUN mvn dependency:go-offline" in dockerfile
    assert "COPY src ./src" in dockerfile
    assert "FROM eclipse-temurin:21-jre-alpine" in dockerfile
    assert "RUN apk add --no-cache tini wget" in dockerfile
    assert "COPY --from=builder /app/app.jar /app/app.jar" in dockerfile
    assert "EXPOSE 8080" in dockerfile
    assert "RUN addgroup -S app && adduser -S app -G app" in dockerfile
    assert "USER app" in dockerfile
    assert "# HEALTHCHECK omitted: no health route found in source" in dockerfile
    assert 'ENTRYPOINT ["/sbin/tini", "--"]' in dockerfile
    assert 'CMD ["java", "-jar", "/app/app.jar"]' in dockerfile
    assert rendered.dockerignore_1.startswith(".git")


def test_java_render_detected_health_and_port(tmp_path: Path) -> None:
    write(
        tmp_path,
        "pom.xml",
        "<project><artifactId>demo</artifactId><dependencies><dependency><groupId>org.springframework.boot</groupId><artifactId>spring-boot-starter-actuator</artifactId></dependency></dependencies></project>\n",
    )
    facts = detect_java(tmp_path)
    rendered = render_java(facts, tmp_path, RenderOptions(port="8080", health="/actuator/health", health_start="60s"))
    dockerfile = rendered.dockerfile_1
    assert "EXPOSE 8080" in dockerfile
    assert "HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \\" in dockerfile
    assert "CMD wget -qO- http://localhost:8080/actuator/health || exit 1" in dockerfile


# ==========================================================================
# Java: detect_java — gradle default (bootJar, wrapper-pinned gradle)
# ==========================================================================


def test_java_detect_gradle_and_render(tmp_path: Path) -> None:
    write(tmp_path, "build.gradle", "plugins { id 'java' }\narchivesBaseName = 'demo'\n")
    write(tmp_path, "gradle/wrapper/gradle-wrapper.properties", "distributionUrl=https://services.gradle.org/distributions/gradle-8.9-bin.zip\n")
    facts = detect_java(tmp_path)
    assert facts.build_tool == "gradle"
    assert facts.package == "demo"
    assert facts.gradle_version == "8.9"
    assert facts.build_cmd == "gradle"
    assert facts.gradle_files_copy == "COPY build.gradle ./"
    assert facts.gradle_src_copy == "COPY src ./src"
    assert "RUN gradle bootJar --no-daemon" in facts.gradle_build
    assert facts.gradle_artifact == "COPY --from=builder /app/app.jar /app/app.jar"
    assert facts.run_cmd == 'CMD ["java", "-jar", "/app/app.jar"]'

    rendered = render_java(facts, tmp_path, RenderOptions(port="8080", health="/health", health_start="60s"))
    assert "FROM gradle:8.9-jdk21 AS builder" in rendered.dockerfile_1
    assert "FROM eclipse-temurin:21-jre-alpine" in rendered.dockerfile_1
    assert "EXPOSE 8080" in rendered.dockerfile_1


# ==========================================================================
# Java: detect_java — detected port, framework health upgrades
# ==========================================================================


def test_java_detect_detected_port(tmp_path: Path) -> None:
    write(tmp_path, "pom.xml", "<project><artifactId>demo</artifactId></project>\n")
    write(tmp_path, "src/main/resources/application.properties", "server.port=3000\n")
    facts = detect_java(tmp_path)
    assert facts.port == "3000"
    assert facts.guessed == ["health"]


def test_java_detect_spring_actuator_health(tmp_path: Path) -> None:
    write(
        tmp_path,
        "pom.xml",
        "<project><artifactId>demo</artifactId><dependencies><dependency><groupId>org.springframework.boot</groupId><artifactId>spring-boot-starter-actuator</artifactId></dependency></dependencies></project>\n",
    )
    facts = detect_java(tmp_path)
    assert facts.framework == "spring"
    assert facts.health_path == "/actuator/health"
    assert facts.health_guessed is False
    assert facts.guessed == ["port"]
    assert facts.health_note == "[PASS] Health: /actuator/health (Spring actuator detected)"
    assert "[PASS] Health: /actuator/health (Spring actuator detected)" in "\n".join(facts.detective_lines())


def test_java_detect_quarkus_smallrye_health(tmp_path: Path) -> None:
    write(
        tmp_path,
        "pom.xml",
        "<project><artifactId>demo</artifactId><dependencies><dependency><groupId>io.quarkus</groupId><artifactId>quarkus-smallrye-health</artifactId></dependency></dependencies></project>\n",
    )
    facts = detect_java(tmp_path)
    assert facts.framework == "quarkus"
    assert facts.health_path == "/q/health"
    assert facts.health_guessed is False
    assert facts.health_note == "[PASS] Health: /q/health (Quarkus smallrye-health detected)"


def test_java_detect_micronaut_gradle_packaging(tmp_path: Path) -> None:
    write(tmp_path, "build.gradle", "plugins { id 'io.micronaut.application' version '3.0.0' }\n")
    facts = detect_java(tmp_path)
    assert facts.framework == "micronaut"
    assert facts.build_tool == "gradle"
    assert "shadowJar" in facts.gradle_build
    assert facts.gradle_artifact == "COPY --from=builder /app/app.jar /app/app.jar"
    assert facts.run_cmd == 'CMD ["java", "-jar", "/app/app.jar"]'


# ==========================================================================
# Java: detect_java — wrapper files and multi-module / multi-project
# ==========================================================================


def test_java_detect_mvnw_wrapper(tmp_path: Path) -> None:
    write(tmp_path, "pom.xml", "<project><artifactId>demo</artifactId></project>\n")
    write(tmp_path, "mvnw", "#!/bin/sh\n")
    (tmp_path / ".mvn").mkdir()
    facts = detect_java(tmp_path)
    assert facts.mvn_cmd == "./mvnw"
    assert facts.mvn_copy == "COPY mvnw ./\nCOPY .mvn/ ./.mvn/"
    assert facts.mvn_chmod == "RUN chmod +x ./mvnw"


def test_java_detect_gradlew_wrapper(tmp_path: Path) -> None:
    write(tmp_path, "build.gradle", "plugins { id 'java' }\n")
    write(tmp_path, "gradlew", "#!/bin/sh\n")
    (tmp_path / "gradle").mkdir()
    facts = detect_java(tmp_path)
    assert facts.build_tool == "gradle"
    assert facts.gradle_cmd == "./gradlew"
    assert facts.gradle_copy == "COPY gradlew ./\nCOPY gradle/ ./gradle/"
    assert facts.gradle_chmod == "RUN chmod +x ./gradlew"


def test_java_detect_gradle_multi_project(tmp_path: Path) -> None:
    write(tmp_path, "build.gradle", "plugins { id 'java' }\n")
    write(tmp_path, "settings.gradle", "include 'app'\n")
    facts = detect_java(tmp_path)
    assert facts.gradle_files_copy == "COPY . ."
    assert facts.gradle_copy == ""
    assert facts.gradle_src_copy == ""
    assert "[PASS] Multi-project gradle: full-context copy" in facts.notes_after_health


def test_java_detect_multi_module_maven(tmp_path: Path) -> None:
    write(tmp_path, "pom.xml", "<project><artifactId>demo</artifactId></project>\n")
    (tmp_path / "module").mkdir()
    write(tmp_path, "module/pom.xml", "<project><artifactId>demo-module</artifactId></project>\n")
    facts = detect_java(tmp_path)
    assert "[PASS] Multi-module maven: full-context copy" in facts.notes_after_health
    assert facts.java_copy1 == "COPY . ."
    assert facts.java_offline == ""
    assert facts.java_copy2 == ""


def test_java_detect_quarkus_packaging(tmp_path: Path) -> None:
    write(
        tmp_path,
        "pom.xml",
        "<project><artifactId>demo</artifactId><dependencies><dependency><groupId>io.quarkus</groupId><artifactId>quarkus-smallrye-health</artifactId></dependency></dependencies></project>\n",
    )
    facts = detect_java(tmp_path)
    assert facts.framework == "quarkus"
    assert facts.mvn_build == "RUN mvn package -DskipTests"
    assert facts.mvn_artifact == "COPY --from=builder /app/target/quarkus-app /app/quarkus-app"
    assert facts.gradle_build == "RUN gradle build --no-daemon"
    assert facts.gradle_artifact == "COPY --from=builder /app/build/quarkus-app /app/quarkus-app"
    assert facts.run_cmd == 'CMD ["java", "-jar", "/app/quarkus-app/quarkus-run.jar"]'


def test_java_detect_settings_xml_private_registry(tmp_path: Path) -> None:
    write(tmp_path, "pom.xml", "<project><artifactId>demo</artifactId></project>\n")
    write(tmp_path, "settings.xml", "<settings><servers /></settings>\n")
    facts = detect_java(tmp_path)
    assert facts.private_registry is True
    assert len(facts.secret_rewrites) == 2
    pattern, replacement, flags = facts.secret_rewrites[0]
    assert pattern == r"^RUN (\./mvnw) "
    assert flags == re.MULTILINE


# ==========================================================================
# Kotlin: detection and rendering
# ==========================================================================


def test_kotlin_detects_markers(tmp_path: Path) -> None:
    assert detects_kotlin(tmp_path) is False
    write(tmp_path, "build.gradle.kts", 'plugins { kotlin("jvm") }\n')
    assert detects_kotlin(tmp_path) is True


@pytest.mark.parametrize(
    ("text", "framework"),
    [
        ('plugins { kotlin("jvm") }\ndependencies { implementation("io.ktor:ktor-server-core:2.3.0") }\n', "ktor"),
        ('plugins { kotlin("jvm") }\ndependencies { implementation("org.springframework.boot:spring-boot-starter") }\n', "spring"),
        ('plugins { kotlin("jvm") }\n', "kotlin"),
    ],
)
def test_kotlin_detect_framework(tmp_path: Path, text: str, framework: str) -> None:
    write(tmp_path, "build.gradle.kts", text)
    facts = detect_kotlin(tmp_path)
    assert facts.framework == framework


def test_kotlin_detect_ktor_packaging(tmp_path: Path) -> None:
    write(tmp_path, "build.gradle.kts", 'plugins { kotlin("jvm") }\ndependencies { implementation("io.ktor:ktor-server-core:2.3.0") }\n')
    write(tmp_path, "settings.gradle.kts", 'rootProject.name = "demoApp"\n')
    facts = detect_kotlin(tmp_path)
    assert facts.gradle_cmd == "gradle"
    assert facts.files_copy == "COPY build.gradle.kts ./\nCOPY settings.gradle* ./"
    assert facts.src_copy == "COPY src ./src"
    assert facts.build == "RUN gradle installDist --no-daemon"
    assert facts.artifact == "COPY --from=builder /app/build/install/demoApp /app/install"
    assert facts.run_cmd == 'CMD ["/app/install/bin/demoApp"]'
    assert "[PASS] Ktor app: demoApp" in facts.notes


def test_kotlin_detect_gradle_wrapper(tmp_path: Path) -> None:
    write(tmp_path, "build.gradle.kts", 'plugins { kotlin("jvm") }\n')
    write(tmp_path, "gradlew", "#!/bin/sh\n")
    (tmp_path / "gradle").mkdir()
    facts = detect_kotlin(tmp_path)
    assert facts.gradle_cmd == "./gradlew"
    assert facts.gradle_copy == "COPY gradlew ./\nCOPY gradle/ ./gradle/"
    assert facts.gradle_chmod == "RUN chmod +x ./gradlew"


def test_kotlin_detect_multi_project(tmp_path: Path) -> None:
    write(tmp_path, "build.gradle.kts", 'plugins { kotlin("jvm") }\n')
    write(tmp_path, "settings.gradle.kts", "include 'app'\n")
    facts = detect_kotlin(tmp_path)
    assert "[PASS] Multi-project gradle: full-context copy" in facts.notes
    assert facts.files_copy == "COPY . ."
    assert facts.gradle_copy == ""
    assert facts.src_copy == ""


def test_kotlin_detect_spring_packaging(tmp_path: Path) -> None:
    write(tmp_path, "build.gradle.kts", 'plugins { kotlin("jvm") }\ndependencies { implementation("org.springframework.boot:spring-boot-starter") }\n')
    facts = detect_kotlin(tmp_path)
    assert facts.build == f"RUN {facts.gradle_cmd} bootJar --no-daemon && {JAR_SELECT_GRADLE}"
    assert facts.artifact == "COPY --from=builder /app/app.jar /app/app.jar"
    assert facts.run_cmd == 'CMD ["java", "-jar", "/app/app.jar"]'


def test_kotlin_detect_plain_entry_from_main_class(tmp_path: Path) -> None:
    write(tmp_path, "build.gradle.kts", 'plugins { kotlin("jvm") }\n')
    write(tmp_path, ".git/generated/Foo.kt", "// generated by the compiler\n")
    write(tmp_path, "src/main/kotlin/com/example/App.kt", "package com.example\n\nclass Main\n\nval port = 8080\n")
    facts = detect_kotlin(tmp_path)
    assert facts.run_cmd == 'CMD ["java", "-cp", "/app/*", "com.example.Main"]'
    assert facts.port == "8080"
    assert "[PASS] Plain Kotlin entry: com.example.Main" in facts.notes


def test_kotlin_detect_plain_entry_from_filename(tmp_path: Path) -> None:
    write(tmp_path, "build.gradle.kts", 'plugins { kotlin("jvm") }\n')
    write(tmp_path, "src/main/kotlin/com/example/Hello.kt", "package com.example\n\nclass Hello\n")
    facts = detect_kotlin(tmp_path)
    assert facts.run_cmd == 'CMD ["java", "-cp", "/app/*", "com.example.HelloKt"]'
    assert "[PASS] Plain Kotlin entry: com.example.HelloKt" in facts.notes


def test_kotlin_detect_plain_without_source(tmp_path: Path) -> None:
    write(tmp_path, "build.gradle.kts", 'plugins { kotlin("jvm") }\n')
    facts = detect_kotlin(tmp_path)
    assert facts.run_cmd == 'CMD ["java", "-jar", "/app/app.jar"]'
    assert "Plain Kotlin has no source entrypoint" in "\n".join(facts.detective_lines())


def test_kotlin_render(tmp_path: Path) -> None:
    write(tmp_path, "build.gradle.kts", 'plugins { kotlin("jvm") }\n')
    facts = detect_kotlin(tmp_path)
    rendered = render_kotlin(facts, tmp_path, RenderOptions())
    dockerfile = rendered.dockerfile_1
    assert "FROM gradle:8.5-jdk21 AS builder" in dockerfile
    assert "FROM eclipse-temurin:21-jre-alpine" in dockerfile
    assert "EXPOSE 8080" in dockerfile
    assert "USER app" in dockerfile


# ==========================================================================
# Swift: detection and rendering
# ==========================================================================


def test_swift_detects_marker(tmp_path: Path) -> None:
    assert detects_swift(tmp_path) is False
    write(tmp_path, "Package.swift", '// swift-tools-version:5.9\n')
    assert detects_swift(tmp_path) is True


def test_swift_image_versions(tmp_path: Path) -> None:
    assert swift_image(tmp_path) == ("swift:5.10-amazonlinux2", "registry default")
    write(tmp_path, "Package.swift", '// swift-tools-version:5.9\nimport PackageDescription\n')
    assert swift_image(tmp_path) == ("swift:5.10-amazonlinux2", "registry default")
    write(tmp_path, "Package.swift", '// swift-tools-version:6.1\nimport PackageDescription\n')
    assert swift_image(tmp_path) == ("swift:6.1-amazonlinux2", "Package.swift")


def test_swift_detect_vapor(tmp_path: Path) -> None:
    write(
        tmp_path,
        "Package.swift",
        '// swift-tools-version:5.9\nimport PackageDescription\n// vapor server\nlet package = Package(name: "myapp", targets: [.executableTarget(name: "myapp")])\n',
    )
    facts = detect_swift(tmp_path)
    assert facts.image == "swift:5.10-amazonlinux2"
    assert facts.image_source == "registry default"
    assert facts.framework == "vapor"
    assert facts.port == "8080"
    assert facts.health_path == "/health"
    assert facts.binary == "myapp"
    assert "[PASS] Framework: vapor" in "\n".join(facts.detective_lines())


def test_swift_render(tmp_path: Path) -> None:
    facts = SwiftFacts(
        language="swift",
        framework="vapor",
        port="8080",
        health_path="/health",
        health_guessed=False,
        image="swift:5.10-amazonlinux2",
        image_source="registry default",
        binary="myapp",
    )
    rendered = render_swift(facts, tmp_path, RenderOptions())
    assert "FROM swift:5.10-amazonlinux2 AS builder" in rendered.dockerfile_1
    assert "RUN swift package resolve" in rendered.dockerfile_1
    assert "RUN swift build -c release" in rendered.dockerfile_1
    assert 'COPY --from=builder /app/.build/release/myapp /usr/local/bin/myapp' in rendered.dockerfile_1
    assert "EXPOSE 8080" in rendered.dockerfile_1
    assert "USER app" in rendered.dockerfile_1


# ==========================================================================
# Scala: detection and rendering
# ==========================================================================


def test_scala_detects_marker(tmp_path: Path) -> None:
    assert detects_scala(tmp_path) is False
    write(tmp_path, "build.sbt", 'name := "demoApp"\n')
    assert detects_scala(tmp_path) is True


@pytest.mark.parametrize(
    ("text", "framework"),
    [
        ('name := "demoApp"\nlibraryDependencies += "com.typesafe.play" %% "play" % "10.0.0"\n', "play"),
        ('name := "demoApp"\nlibraryDependencies += "akka-http" %% "akka" % "2.6.20"\n', "akka"),
        ('name := "demoApp"\nlibraryDependencies += "http4s" %% "http4s" % "0.23.27"\n', "http4s"),
        ('name := "demoApp"\n', "scala"),
    ],
)
def test_scala_detect_framework(tmp_path: Path, text: str, framework: str) -> None:
    write(tmp_path, "build.sbt", text)
    facts = detect_scala(tmp_path)
    assert facts.framework == framework


def test_scala_detect_full_flow(tmp_path: Path) -> None:
    write(tmp_path, "build.sbt", 'name := "demoApp"\nmainClass := Some("com.example.Main")\n')
    (tmp_path / "project").mkdir()
    write(tmp_path, "project/build.properties", "sbt.version=1.9.9\n")
    facts = detect_scala(tmp_path)
    assert facts.framework == "scala"
    assert facts.port == "9000"
    assert facts.builder_image == "eclipse-temurin:11-jdk"
    assert facts.project_copy == "COPY project/ ./project/"
    assert facts.pre_binary_warnings == ["project/build.properties sbt 1.9: frozen builder ships sbt 1.5.5 - override with SBT_IMAGE=<tag> if needed"]
    assert "[PASS] Binary: demoapp" in "\n".join(facts.scala_detective_lines())
    assert facts.packaging == "package"
    assert facts.build == "RUN sbt package"
    assert facts.artifact == "COPY --from=builder /app/target/scala-*/*.jar /app/"
    assert facts.run_cmd == 'CMD ["java", "-cp", "/app/*", "com.example.Main"]'


def test_scala_detect_play_packaging(tmp_path: Path) -> None:
    write(tmp_path, "build.sbt", 'name := "demoApp"\nenablePlugins(PlayScala)\n')
    facts = detect_scala(tmp_path)
    assert facts.packaging == "dist"
    assert facts.build == "RUN sbt dist"
    assert facts.artifact == "COPY --from=builder /app/target/universal/*.zip .\nRUN unzip ./*.zip && mv -- */ /app"
    assert facts.run_cmd == 'CMD ["/app/bin/demoapp"]'


def test_scala_detect_native_packager_stage(tmp_path: Path) -> None:
    write(tmp_path, "build.sbt", 'name := "demoApp"\nlibraryDependencies += "com.typesafe.sbt" %% "sbt-native-packager" % "1.9.0"\n')
    facts = detect_scala(tmp_path)
    assert facts.packaging == "stage"
    assert facts.build == "RUN sbt stage"
    assert facts.artifact == f"COPY --from=builder /app/target/universal/stage /app/stage\nRUN chmod +x /app/stage/bin/{facts.binary}"
    assert facts.run_cmd == f'CMD ["/app/stage/bin/{facts.binary}"]'


def test_scala_detect_sbt_image_override_and_java_pin(tmp_path: Path) -> None:
    write(tmp_path, "build.sbt", 'name := "demoApp"\n')
    facts = detect_scala(tmp_path, java_pinned=True)
    assert "Scala project pins Java 21" in facts.fatal

    overridden = detect_scala(tmp_path, java_pinned=True, sbt_image="sbt:1.9.9-jdk17")
    assert overridden.fatal == ""
    assert overridden.builder_image == "sbt:1.9.9-jdk17"
    assert overridden.bootstrap == ""
    assert "[PASS] Scala builder override: sbt:1.9.9-jdk17" in overridden.notes


def test_scala_detect_plain_without_main(tmp_path: Path) -> None:
    write(tmp_path, "build.sbt", 'name := "demoApp"\n')
    facts = detect_scala(tmp_path)
    assert facts.packaging == "package"
    assert facts.warnings == ["No mainClass in build.sbt - CMD left as TODO"]
    assert "No mainClass in build.sbt - CMD left as TODO" in "\n".join(facts.scala_detective_lines())


def test_scala_render(tmp_path: Path) -> None:
    write(tmp_path, "build.sbt", 'name := "demoApp"\nmainClass := Some("com.example.Main")\n')
    facts = detect_scala(tmp_path)
    rendered = render_scala(facts, tmp_path, RenderOptions())
    dockerfile = rendered.dockerfile_1
    assert "FROM eclipse-temurin:11-jdk AS builder" in dockerfile
    assert "RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl unzip" in dockerfile
    assert "COPY build.sbt ./" in dockerfile
    assert "RUN sbt update" in dockerfile
    assert "RUN sbt package" in dockerfile
    assert "FROM eclipse-temurin:11-jre-alpine" in dockerfile
    assert "RUN apk add --no-cache bash tini wget unzip" in dockerfile
    assert "EXPOSE 9000" in dockerfile
    assert "USER app" in dockerfile
    assert 'CMD ["java", "-cp", "/app/*", "com.example.Main"]' in dockerfile


# ==========================================================================
# Shared helper branches used by the JVM detectors
# ==========================================================================


def test_java_first_match_helpers(tmp_path: Path) -> None:
    write(tmp_path, "src/main/java/com/demo/DemoApplication.java", "package com.demo;\n\npublic class DemoApplication {\n}\n")
    assert _first_match(tmp_path, r"DemoApplication", ("*.java",)).startswith("public class DemoApplication")
    assert _any_match(tmp_path, r"actuator", ("*.java", "*.xml", "*.properties", "*.yml", "*.yaml")) is False
