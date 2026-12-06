# Configuration reference

Generated from `docker_file_generator/registry.py` - do not edit by hand.
Every option below has a type, a default, an explanation and the
Dockerfile section it affects.

| Option | Type | Default | Environment | Affects | Explanation |
| --- | --- | --- | --- | --- | --- |
| `backing_services.cassandra.image` | image | `"cassandra:4.1"` | - | compose.yaml | Cassandra backing service image. |
| `backing_services.cassandra.port` | integer | `9042` | - | compose.yaml | Cassandra backing service port. |
| `backing_services.elasticsearch.image` | image | `"elasticsearch:8.15.0"` | - | compose.yaml | Elasticsearch backing service image. |
| `backing_services.elasticsearch.port` | integer | `9200` | - | compose.yaml | Elasticsearch backing service port. |
| `backing_services.kafka.image` | image | `"apache/kafka:3.7.0"` | - | compose.yaml | Kafka backing service image. |
| `backing_services.kafka.port` | integer | `9092` | - | compose.yaml | Kafka backing service port. |
| `backing_services.mariadb.image` | image | `"mariadb:11"` | - | compose.yaml | MariaDB backing service image. |
| `backing_services.mariadb.port` | integer | `3306` | - | compose.yaml | MariaDB backing service port. |
| `backing_services.memcached.image` | image | `"memcached:1.6.45-alpine"` | - | compose.yaml | Memcached backing service image. |
| `backing_services.memcached.port` | integer | `11211` | - | compose.yaml | Memcached backing service port. |
| `backing_services.minio.image` | image | `"quay.io/minio/minio:RELEASE.2025-09-07T16-13-09Z.hotfix.7aa24e772"` | - | compose.yaml | MinIO backing service image. |
| `backing_services.minio.port` | integer | `9000` | - | compose.yaml | MinIO backing service port. |
| `backing_services.mongo.image` | image | `"mongo:6.0.6"` | - | compose.yaml | MongoDB backing service image. |
| `backing_services.mongo.port` | integer | `27017` | - | compose.yaml | MongoDB backing service port. |
| `backing_services.mssql.image` | image | `"mcr.microsoft.com/mssql/server:2022-CU14-ubuntu-22.04"` | - | compose.yaml | SQL Server backing service image. |
| `backing_services.mssql.port` | integer | `1433` | - | compose.yaml | SQL Server backing service port. |
| `backing_services.mysql.image` | image | `"mysql:8.0"` | - | compose.yaml | MySQL backing service image. |
| `backing_services.mysql.port` | integer | `3306` | - | compose.yaml | MySQL backing service port. |
| `backing_services.nats.image` | image | `"nats:2.10-alpine"` | - | compose.yaml | NATS backing service image. |
| `backing_services.nats.port` | integer | `4222` | - | compose.yaml | NATS backing service port. |
| `backing_services.neo4j.image` | image | `"neo4j:5-community"` | - | compose.yaml | Neo4j backing service image. |
| `backing_services.neo4j.port` | integer | `7474` | - | compose.yaml | Neo4j HTTP backing service port. |
| `backing_services.postgres.image` | image | `"postgres:16-alpine"` | - | compose.yaml | PostgreSQL backing service image. |
| `backing_services.postgres.port` | integer | `5432` | - | compose.yaml | PostgreSQL backing service port. |
| `backing_services.rabbitmq.image` | image | `"rabbitmq:3.11.17-management-alpine"` | - | compose.yaml | RabbitMQ backing service image. |
| `backing_services.rabbitmq.port` | integer | `5672` | - | compose.yaml | RabbitMQ backing service port. |
| `backing_services.redis.image` | image | `"redis:7-alpine"` | - | compose.yaml | Redis backing service image. |
| `backing_services.redis.port` | integer | `6379` | - | compose.yaml | Redis backing service port. |
| `defaults.compose_bind` | enum | `"127.0.0.1"` | `COMPOSE_BIND` | compose.yaml ports | Host address used for published application ports. |
| `defaults.health` | path | `"/health"` | `HEALTH` | HEALTHCHECK | Fallback health endpoint path. |
| `defaults.health_start` | duration | `"10s"` | - | HEALTHCHECK | Default healthcheck start period. |
| `defaults.port` | integer | `8080` | `PORT` | EXPOSE, healthcheck, runtime command | Fallback application port when detection finds no stronger signal. |
| `defaults.stopsignal` | signal | `""` | `STOPSIGNAL` | STOPSIGNAL | Optional container stop signal. |
| `escape_hatches.copy` | multiline | `""` | `EXTRA_COPY` | Dockerfile | Allowlisted extra COPY instructions. |
| `escape_hatches.directives` | multiline | `""` | `EXTRA_DIRECTIVES` | Dockerfile | Allowlisted extra top-level Dockerfile directives. |
| `escape_hatches.run` | multiline | `""` | `EXTRA_RUN` | Dockerfile | Allowlisted extra RUN instructions. |
| `frameworks.fastify.start` | command | `"npm start"` | - | CMD | Explicit Fastify start command. |
| `frameworks.laravel.docroot` | string | `"public"` | - | nginx root | Laravel public document root. |
| `frameworks.rails.docroot` | string | `"public"` | - | nginx root | Rails public document root. |
| `frameworks.spring.health_paths` | list | `"/actuator/health/liveness,/actuator/health"` | - | HEALTHCHECK, HEALTH_PATH | Spring health endpoint candidates. |
| `images.alpine` | image_version | `"3.24.1"` | - | FROM | Alpine base image version. |
| `images.clojure_lein` | image | `"clojure:tools-deps:1.11.1.1435-jdk-21"` | - | FROM | Clojure Lein image. |
| `images.clojure_tools_deps` | image | `"clojure:temurin-21-tools-deps"` | - | FROM | Clojure tools.deps image. |
| `images.conda` | image | `"continuumio/miniconda3:24.11.1-0"` | - | FROM | Conda Python image. |
| `images.deno` | image | `"denoland/deno:alpine"` | - | FROM | Deno runtime image. |
| `images.dotnet_major` | integer | `8` | - | FROM | .NET major SDK/runtime version. |
| `images.elixir` | image | `"elixir:1.15-alpine"` | - | FROM | Default Elixir base image. |
| `images.gradle` | image | `"gradle:8.5-jdk21"` | - | FROM | Gradle builder image. |
| `images.gradle_version` | version | `"8.5"` | - | FROM | Gradle version used when no wrapper exists. |
| `images.haskell` | image | `"haskell:9.4"` | - | FROM | Default Haskell toolchain image. |
| `images.java_major` | integer | `21` | - | FROM, healthcheck | Java major version. |
| `images.maven` | image | `"maven:3.9-eclipse-temurin-21"` | - | FROM | Maven builder image. |
| `images.nginx` | image | `"nginx:1.30-alpine"` | - | FROM | SPA nginx runtime image. |
| `images.node` | image | `"node:20-alpine"` | - | FROM | Default Node.js base image. |
| `images.php` | image | `"php:8.2-fpm-alpine"` | - | FROM | Default PHP-FPM base image. |
| `images.python` | image | `"python:3.12.4-alpine"` | - | FROM | Default Python base image. |
| `images.ruby` | image | `"ruby:3.2-alpine"` | - | FROM | Default Ruby base image. |
| `images.rust` | image_version | `"1.89-alpine"` | - | FROM, Cargo build | Rust builder image version. |
| `images.sbt` | image | `"eclipse-temurin:11-jdk"` | - | FROM | Scala SBT builder image. |
| `images.swift` | image | `"swift:5.10-amazonlinux2"` | - | FROM | Default Swift toolchain image. |
| `languages.clojure.default_port` | integer | `9000` | - | EXPOSE | Fallback Clojure application port. |
| `languages.csharp.default_port` | integer | `5000` | - | EXPOSE, ASPNETCORE_URLS | Fallback .NET application port. |
| `languages.elixir.default_port` | integer | `4000` | - | EXPOSE | Fallback Elixir application port. |
| `languages.go.default_port` | integer | `8080` | - | EXPOSE | Fallback Go application port. |
| `languages.haskell.default_port` | integer | `8080` | - | EXPOSE | Fallback Haskell application port. |
| `languages.java.default_port` | integer | `8080` | - | EXPOSE, runtime command | Fallback Java application port. |
| `languages.kotlin.default_port` | integer | `8080` | - | EXPOSE, runtime command | Fallback Kotlin application port. |
| `languages.node.default_port` | integer | `3000` | - | EXPOSE, runtime command | Fallback Node.js application port. |
| `languages.php.default_port` | integer | `8000` | - | EXPOSE, nginx listen | Fallback PHP application port. |
| `languages.python.default_port` | integer | `8000` | - | EXPOSE, uvicorn command | Fallback Python application port. |
| `languages.ruby.default_port` | integer | `8080` | - | EXPOSE, runtime command | Fallback Ruby application port. |
| `languages.rust.default_port` | integer | `8000` | - | EXPOSE | Fallback Rust application port. |
| `languages.scala.default_port` | integer | `9000` | - | EXPOSE | Fallback Scala application port. |
| `languages.spa.default_port` | integer | `3000` | - | EXPOSE | Fallback SPA development server port. |
| `languages.swift.default_port` | integer | `8080` | - | EXPOSE | Fallback Swift application port. |
| `release_assets.asset_sha_url` | url | `""` | `D2_ASSET_SHA_URL` | Dockerfile.release | Optional Dockerfile.release checksum URL template. |
| `release_assets.asset_url` | url | `""` | `D2_ASSET_URL` | Dockerfile.release | Optional Dockerfile.release asset URL template. |
| `release_assets.default_release` | string | `"latest"` | - | Dockerfile.release | Default release selector for generated Dockerfile.release. |
