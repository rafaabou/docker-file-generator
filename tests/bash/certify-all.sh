#!/usr/bin/env bash
set -Eeuo pipefail

PROJECT_TITLE="Docker File Generator"
PROJECT_SUBTITLE="Language Support - Complete command reference for 15 supported languages and targets"
AUTHOR_NAME="Mohamed Rafaa TOUNEKTI"
AUTHOR_ROLE="DevOps & DevSecOps Engineer"
AUTHOR_LINKEDIN="linkedin.com/in/mohamed-rafaa-tounekti"
AUTHOR_EMAIL="rafaabou@gmail.com"
AUTHOR_GITHUB="github.com/rafaabou"
AUTHOR_YEAR="2026"

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd -- "$SCRIPT_DIR/../.." && pwd)"
GENERATOR="${CERTIFY_GENERATOR:-$ROOT_DIR/create-dockerfile.sh}"
BUILD_TIMEOUT="${CERTIFY_BUILD_TIMEOUT:-3600}"
GEN_TIMEOUT="${CERTIFY_GEN_TIMEOUT:-300}"
CLI_TIMEOUT="${CERTIFY_CLI_TIMEOUT:-180}"
HTTP_RETRIES="${CERTIFY_HTTP_RETRIES:-120}"
# Probe host: loopback by default; set CERTIFY_HTTP_HOST when Docker runs inside
# a VM or DinD and the published port is only reachable through another address.
HTTP_HOST="${CERTIFY_HTTP_HOST:-127.0.0.1}"
case "$HTTP_HOST" in
    127.0.0.1|localhost|::1) PUBLISH_HOST="127.0.0.1" ;;
    *) PUBLISH_HOST="0.0.0.0" ;;
esac
BUILD_FLAGS=()
case "${CERTIFY_OFFLINE:-0}" in 1|true|yes) BUILD_FLAGS=(--network=none);; esac
RUN_ID="${CERTIFY_RUN_ID:-$$}"
RUN_ID="${RUN_ID//[^A-Za-z0-9_.-]/-}"
[ -n "$RUN_ID" ] || RUN_ID="fallback"
print_identity() {
    printf '%s\n' "$PROJECT_TITLE" "$PROJECT_SUBTITLE" "At a glance — 15 supported languages and targets: Python, Go, Node.js, Rust, Java, Kotlin, Ruby, C#, PHP, Swift, Scala, Elixir, Clojure, Haskell, SPA frameworks (Vue, Vite, React-style)" "$AUTHOR_NAME" "$AUTHOR_ROLE" "LinkedIn: https://$AUTHOR_LINKEDIN" "Email: $AUTHOR_EMAIL" "GitHub: https://$AUTHOR_GITHUB" "$AUTHOR_YEAR"
}
print_identity
printf '%s\n' "Supported languages and targets: Python, Go, Node.js, Rust, Java, Kotlin, Ruby, C#, PHP, Swift, Scala, Elixir, Clojure, Haskell, SPA"

ALL_TARGETS=(
    python
    go
    node
    rust
    java
    kotlin
    ruby
    csharp
    php
    swift
    scala
    elixir
    clojure
    haskell
    spa
)
TARGETS=("${ALL_TARGETS[@]}")
if [ -n "${CERTIFY_TARGETS:-}" ]; then
    IFS=',' read -r -a TARGETS <<< "$CERTIFY_TARGETS"
    for requested_target in "${TARGETS[@]}"; do
        found_target=0
        for allowed_target in "${ALL_TARGETS[@]}"; do
            [ "$requested_target" = "$allowed_target" ] && found_target=1
        done
        [ "$found_target" = "1" ] || { printf 'unknown certification target: %s\n' "$requested_target" >&2; exit 2; }
    done
else
    [ "${#TARGETS[@]}" -eq 15 ] || { printf 'target count is %s, expected 15\n' "${#TARGETS[@]}" >&2; exit 2; }
fi

WORK_OWNED=0
# CERTIFY_CONFIG: path to a dockerfile.yaml applied to every generated fixture,
# so the same 15 targets are certified against a NON-DEFAULT resolved
# configuration (image / language / backing-service overrides).
CERTIFY_CONFIG="${CERTIFY_CONFIG:-}"
if [ -n "$CERTIFY_CONFIG" ]; then
    [ -f "$CERTIFY_CONFIG" ] || { printf 'CERTIFY_CONFIG not found: %s\n' "$CERTIFY_CONFIG" >&2; exit 2; }
    printf 'Applying non-default config: %s\n' "$CERTIFY_CONFIG"
fi

if [ -n "${CERTIFY_WORK:-}" ]; then
    WORK="$CERTIFY_WORK"
    mkdir -p "$WORK"
else
    WORK="$(mktemp -d "${TMPDIR:-/tmp}/certify-all.XXXXXX")"
    WORK_OWNED=1
fi
TARGET_ROOT="$WORK/$RUN_ID"
mkdir -p "$TARGET_ROOT"
FAILURES=0
KEEP_WORK=0
case "${CERTIFY_KEEP_WORK:-0}" in 1|true|yes) KEEP_WORK=1;; esac
CONTAINERS=()
IMAGES=()

cleanup() {
    local rc=$?
    local item
    trap - EXIT
    for item in "${CONTAINERS[@]}"; do
        docker rm -f -v "$item" >/dev/null 2>&1 || true
    done
    for item in "${IMAGES[@]}"; do
        docker image rm -f "$item" >/dev/null 2>&1 || true
    done
    if [ "$WORK_OWNED" = "1" ] && [ "$KEEP_WORK" != "1" ] && [ "$FAILURES" -eq 0 ]; then
        rm -rf "$WORK"
    else
        printf 'workspace kept at %s\n' "$WORK" >&2
    fi
    exit "$rc"
}
trap cleanup EXIT
trap 'exit 130' INT TERM

for required_command in docker curl timeout awk grep; do
    if ! command -v "$required_command" >/dev/null 2>&1; then
        printf 'missing required command: %s\n' "$required_command" >&2
        exit 2
    fi
done
if [ ! -f "$GENERATOR" ]; then
    printf 'generator not found: %s\n' "$GENERATOR" >&2
    exit 2
fi
if ! docker info >/dev/null 2>&1; then
    printf 'Docker daemon is not available\n' >&2
    exit 2
fi

write_fixture() {
    local target="$1"
    local dir="$2"
    mkdir -p "$dir" || return 1
    case "$target" in
        python)
            cat > "$dir/requirements.txt" <<'PY_REQUIREMENTS'
uvicorn==0.29.0
PY_REQUIREMENTS
            cat > "$dir/main.py" <<'PY_MAIN'
async def app(scope, receive, send):
    if scope["type"] == "lifespan":
        while True:
            message = await receive()
            if message["type"] == "lifespan.startup":
                await send({"type": "lifespan.startup.complete"})
            elif message["type"] == "lifespan.shutdown":
                await send({"type": "lifespan.shutdown.complete"})
                return
    path = scope.get("path", "/")
    if path == "/":
        body = b"cert-python"
        status = 200
    elif path == "/health":
        body = b"ok"
        status = 200
    else:
        body = b"not-found"
        status = 404
    await send({"type": "http.response.start", "status": status, "headers": [(b"content-type", b"text/plain")]})
    await send({"type": "http.response.body", "body": body})
PY_MAIN
            ;;
        go)
            cat > "$dir/go.mod" <<'GO_MODULE'
module example.com/cert-go

go 1.22
GO_MODULE
            cat > "$dir/main.go" <<'GO_MAIN'
package main

import (
    "fmt"
    "net/http"
    "os"
)

func main() {
    if os.Getenv("CERT_CLI") == "1" {
        fmt.Println("cert-go")
        return
    }
    http.HandleFunc("/health", func(w http.ResponseWriter, r *http.Request) {
        _, _ = w.Write([]byte("ok"))
    })
    http.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
        _, _ = w.Write([]byte("cert-go"))
    })
    fmt.Println("cert-go-running")
    if err := http.ListenAndServe(":8080", nil); err != nil {
        panic(err)
    }
}
GO_MAIN
            ;;
        node)
            cat > "$dir/package.json" <<'NODE_PACKAGE'
{"name":"cert-node","private":true,"main":"index.js","scripts":{"start":"node index.js"}}
NODE_PACKAGE
            cat > "$dir/index.js" <<'NODE_MAIN'
const http = require("node:http");

if (process.env.CERT_CLI === "1") {
    console.log("cert-node");
    process.exit(0);
}

const server = http.createServer((request, response) => {
    const path = request.url.split("?")[0];
    const body = path === "/health" ? "ok" : path === "/" ? "cert-node" : "not-found";
    const status = path === "/health" || path === "/" ? 200 : 404;
    response.writeHead(status, {"content-type": "text/plain"});
    response.end(body);
});

server.listen(8080, "0.0.0.0");
NODE_MAIN
            ;;
        rust)
            cat > "$dir/Cargo.toml" <<'RUST_MANIFEST'
[package]
name = "cert-rust"
version = "0.1.0"
edition = "2021"
RUST_MANIFEST
            mkdir -p "$dir/src" || return 1
            cat > "$dir/src/main.rs" <<'RUST_MAIN'
use std::env;
use std::io::{Read, Write};
use std::net::TcpListener;

fn main() {
    if env::var("CERT_CLI").as_deref() == Ok("1") {
        println!("cert-rust");
        return;
    }
    let listener = TcpListener::bind("0.0.0.0:8080").unwrap();
    for stream in listener.incoming() {
        let mut stream = stream.unwrap();
        let mut buffer = [0_u8; 2048];
        let _ = stream.read(&mut buffer);
        let request = String::from_utf8_lossy(&buffer);
        let body = if request.starts_with("GET /health ") { "ok" } else { "cert-rust" };
        let response = format!("HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}", body.len(), body);
        let _ = stream.write_all(response.as_bytes());
    }
}
RUST_MAIN
            ;;
        java)
            mkdir -p "$dir/src/main/java/cert" || return 1
            cat > "$dir/pom.xml" <<'JAVA_POM'
<project xmlns="http://maven.apache.org/POM/4.0.0" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>cert</groupId>
  <artifactId>cert-java</artifactId>
  <version>1.0.0</version>
  <properties>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <maven.compiler.release>17</maven.compiler.release>
  </properties>
  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
        <configuration>
          <release>17</release>
        </configuration>
      </plugin>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-jar-plugin</artifactId>
        <version>3.4.2</version>
        <configuration>
          <archive>
            <manifest>
              <mainClass>cert.Main</mainClass>
            </manifest>
          </archive>
        </configuration>
      </plugin>
    </plugins>
  </build>
</project>
JAVA_POM
            cat > "$dir/src/main/java/cert/Main.java" <<'JAVA_MAIN'
package cert;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;

public final class Main {
    public static void main(String[] args) throws Exception {
        if ("1".equals(System.getenv("CERT_CLI"))) {
            System.out.println("cert-java");
            return;
        }
        HttpServer server = HttpServer.create(new InetSocketAddress(8080), 0);
        server.createContext("/health", exchange -> respond(exchange, "ok"));
        server.createContext("/", exchange -> respond(exchange, "cert-java"));
        server.start();
    }

    private static void respond(HttpExchange exchange, String body) throws IOException {
        byte[] bytes = body.getBytes("UTF-8");
        exchange.getResponseHeaders().set("Content-Type", "text/plain");
        exchange.sendResponseHeaders(200, bytes.length);
        try (var output = exchange.getResponseBody()) {
            output.write(bytes);
        }
    }
}
JAVA_MAIN
            ;;
        kotlin)
            mkdir -p "$dir/src/main/kotlin/cert" || return 1
            cat > "$dir/build.gradle.kts" <<'KOTLIN_BUILD'
import org.gradle.jvm.tasks.Jar

plugins {
    kotlin("jvm") version "2.0.21"
}

repositories {
    mavenCentral()
}

dependencies {
    implementation(kotlin("stdlib"))
}

tasks.jar {
    archiveFileName.set("app-all.jar")
    manifest {
        attributes["Main-Class"] = "cert.MainKt"
    }
    from(sourceSets.main.get().output)
    from(configurations.runtimeClasspath.get().map { if (it.isDirectory) it else zipTree(it) })
}
KOTLIN_BUILD
            cat > "$dir/src/main/kotlin/cert/Main.kt" <<'KOTLIN_MAIN'
package cert

import com.sun.net.httpserver.HttpExchange
import com.sun.net.httpserver.HttpServer
import java.net.InetSocketAddress

fun main() {
    if (System.getenv("CERT_CLI") == "1") {
        println("cert-kotlin")
        return
    }
    val server = HttpServer.create(InetSocketAddress(8080), 0)
    server.createContext("/health") { exchange -> respond(exchange, "ok") }
    server.createContext("/") { exchange -> respond(exchange, "cert-kotlin") }
    server.start()
}

private fun respond(exchange: HttpExchange, body: String) {
    val bytes = body.toByteArray()
    exchange.responseHeaders.add("Content-Type", "text/plain")
    exchange.sendResponseHeaders(200, bytes.size.toLong())
    exchange.responseBody.use { output -> output.write(bytes) }
}
KOTLIN_MAIN
            ;;
        ruby)
            cat > "$dir/Gemfile" <<'RUBY_GEMFILE'
source "https://rubygems.org"
gem "sinatra", "3.2.0"
gem "puma", "6.4.2"
RUBY_GEMFILE
            cat > "$dir/app.rb" <<'RUBY_MAIN'
require "sinatra/base"
require "puma"

if ENV["CERT_CLI"] == "1"
  puts "cert-ruby"
  exit 0
end

class CertificationApp < Sinatra::Base
  set :bind, "0.0.0.0"
  set :port, 8080
  get("/health") { "ok" }
  get("/") { "cert-ruby" }
  run! if app_file == $0
end
RUBY_MAIN
            ;;
        csharp)
            cat > "$dir/cert-csharp.csproj" <<'CSHARP_PROJECT'
<Project Sdk="Microsoft.NET.Sdk.Web">
  <PropertyGroup>
    <TargetFramework>net8.0</TargetFramework>
    <AssemblyName>cert-csharp</AssemblyName>
    <Nullable>enable</Nullable>
    <ImplicitUsings>enable</ImplicitUsings>
  </PropertyGroup>
</Project>
CSHARP_PROJECT
            cat > "$dir/Program.cs" <<'CSHARP_MAIN'
var builder = WebApplication.CreateBuilder(args);
builder.WebHost.UseUrls("http://0.0.0.0:8080");
var app = builder.Build();
app.MapGet("/", () => "cert-csharp");
app.MapGet("/health", () => "ok");

if (Environment.GetEnvironmentVariable("CERT_CLI") == "1")
{
    Console.WriteLine("cert-csharp");
    return;
}

app.Run();
CSHARP_MAIN
            ;;
        php)
            cat > "$dir/composer.json" <<'PHP_COMPOSER'
{
  "name": "cert/php",
  "description": "certification fixture",
  "require": {}
}
PHP_COMPOSER
            cat > "$dir/index.php" <<'PHP_INDEX'
<?php
$port = 8080;
$path = parse_url($_SERVER['REQUEST_URI'] ?? '/', PHP_URL_PATH) ?: '/';
header('Content-Type: text/plain');
if ($path === '/health') {
    echo "ok\n";
} elseif ($path === '/') {
    echo "cert-php\n";
} else {
    http_response_code(404);
    echo "not-found\n";
}
PHP_INDEX
            cat > "$dir/cli.php" <<'PHP_CLI'
<?php
echo "cert-php\n";
PHP_CLI
            ;;
        swift)
            mkdir -p "$dir/Sources/CertSwift" || return 1
            cat > "$dir/Package.swift" <<'SWIFT_PACKAGE'
// swift-tools-version:5.9
import PackageDescription

let package = Package(
    name: "CertSwift",
    targets: [.executableTarget(name: "CertSwift")]
)
SWIFT_PACKAGE
            cat > "$dir/Sources/CertSwift/main.swift" <<'SWIFT_MAIN'
import Foundation

if ProcessInfo.processInfo.environment["CERT_CLI"] == "1" {
    print("cert-swift")
} else {
    print("cert-swift-running")
    while true {
        Thread.sleep(forTimeInterval: 3600)
    }
}
SWIFT_MAIN
            ;;
        scala)
            mkdir -p "$dir/project" "$dir/src/main/scala/cert" || return 1
            cat > "$dir/build.sbt" <<'SCALA_BUILD'
name := "cert-scala"
version := "0.1.0"
scalaVersion := "2.13.6"
mainClass := Some("cert.Main")
enablePlugins(JavaAppPackaging)
SCALA_BUILD
            cat > "$dir/project/plugins.sbt" <<'SCALA_PLUGIN'
addSbtPlugin("com.github.sbt" % "sbt-native-packager" % "1.9.16")
SCALA_PLUGIN
            cat > "$dir/src/main/scala/cert/Main.scala" <<'SCALA_MAIN'
package cert

import com.sun.net.httpserver.{HttpExchange, HttpServer}
import java.net.InetSocketAddress

object Main {
    def main(args: Array[String]): Unit = {
        if (sys.env.get("CERT_CLI").contains("1")) {
            println("cert-scala")
            return
        }
        val server = HttpServer.create(new InetSocketAddress(8080), 0)
        server.createContext("/health", exchange => respond(exchange, "ok"))
        server.createContext("/", exchange => respond(exchange, "cert-scala"))
        server.start()
    }

    private def respond(exchange: HttpExchange, body: String): Unit = {
        val bytes = body.getBytes("UTF-8")
        exchange.getResponseHeaders.add("Content-Type", "text/plain")
        exchange.sendResponseHeaders(200, bytes.length)
        val output = exchange.getResponseBody
        try output.write(bytes)
        finally output.close()
    }
}
SCALA_MAIN
            ;;
        elixir)
            mkdir -p "$dir/lib/cert_elixir" || return 1
            cat > "$dir/mix.exs" <<'ELIXIR_MIX'
defmodule CertElixir.MixProject do
  use Mix.Project

  def project do
    [
      app: :cert_elixir,
      version: "0.1.0",
      elixir: "~> 1.15",
      start_permanent: false
    ]
  end

  def application do
    [mod: {CertElixir.Application, []}, extra_applications: [:logger]]
  end
end
ELIXIR_MIX
            cat > "$dir/lib/cert_elixir/application.ex" <<'ELIXIR_APP'
defmodule CertElixir.Application do
  use Application

  @impl true
  def start(_type, _args) do
    if System.get_env("CERT_CLI") == "1" do
      IO.puts("cert-elixir")
      System.halt(0)
    else
      Process.sleep(:infinity)
    end

    {:ok, []}
  end
end
ELIXIR_APP
            ;;
        clojure)
            mkdir -p "$dir/src/cert" || return 1
            cat > "$dir/project.clj" <<'CLOJURE_PROJECT'
(defproject cert-clojure "0.1.0"
  :description "certification fixture"
  :dependencies [[org.clojure/clojure "1.11.1"]]
  :main cert.core
  :aot :all
  :uberjar-name "cert-clojure.jar")
CLOJURE_PROJECT
            cat > "$dir/src/cert/core.clj" <<'CLOJURE_MAIN'
(ns cert.core
  (:gen-class)
  (:import [java.net ServerSocket]))

(defn respond [socket]
  (let [input (.getInputStream socket)
        buffer (byte-array 2048)
        _ (.read input buffer)
        request (String. buffer "UTF-8")
        body (if (re-find #"GET /health" request) "ok" "cert-clojure")
        output (.getOutputStream socket)
        bytes (.getBytes (str "HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: " (count (.getBytes body "UTF-8")) "\r\nConnection: close\r\n\r\n" body) "UTF-8")]
    (.write output bytes)
    (.flush output)))

(defn -main [& _args]
  (if (= "1" (System/getenv "CERT_CLI"))
    (println "cert-clojure")
    (let [server (ServerSocket. 8080)]
      (loop []
        (let [socket (.accept server)]
          (try
            (respond socket)
            (catch Throwable _ nil)
            (finally (.close socket)))
          (recur))))))
CLOJURE_MAIN
            ;;
        haskell)
            cat > "$dir/cert-haskell.cabal" <<'HASKELL_CABAL'
cabal-version: 2.4
name: cert-haskell
version: 0.1.0
build-type: Simple

executable cert-haskell
  main-is: Main.hs
  hs-source-dirs: .
  build-depends: base >= 4.14 && < 5
  default-language: Haskell2010
HASKELL_CABAL
            cat > "$dir/cabal.project" <<'HASKELL_PROJECT'
packages: .
package cert-haskell
HASKELL_PROJECT
            cat > "$dir/Main.hs" <<'HASKELL_MAIN'
module Main where

import Control.Concurrent (threadDelay)
import Control.Monad (forever)
import System.Environment (lookupEnv)

main :: IO ()
main = do
  cli <- lookupEnv "CERT_CLI"
  if cli == Just "1"
    then putStrLn "cert-haskell"
    else putStrLn "cert-haskell-running" >> forever (threadDelay 3600000)
HASKELL_MAIN
            ;;
        spa)
            cat > "$dir/package.json" <<'SPA_PACKAGE'
{"name":"cert-spa","private":true,"scripts":{"build":"mkdir -p dist && printf 'cert-spa' > dist/index.html"}}
SPA_PACKAGE
            cat > "$dir/vite.config.js" <<'SPA_VITE'
export default {}
SPA_VITE
            cat > "$dir/index.html" <<'SPA_INDEX'
<!doctype html>
<html><body>cert-spa</body></html>
SPA_INDEX
            cat > "$dir/nginx.conf" <<'SPA_NGINX'
server {
    listen 8080;
    server_name _;
    root /usr/share/nginx/html;
    index index.html;
    location = /health {
        return 200 "ok";
    }
    location / {
        try_files $uri $uri/ /index.html;
    }
}
SPA_NGINX
            ;;
        *)
            return 1
            ;;
    esac
}

target_kind() {
    case "$1" in
        python|go|node|rust|java|kotlin|ruby|csharp|php|scala|clojure|spa) printf '%s\n' http ;;
        swift|elixir|haskell) printf '%s\n' cli ;;
        *) return 1 ;;
    esac
}

target_expected() {
    case "$1" in
        python) printf '%s\n' cert-python ;;
        go) printf '%s\n' cert-go ;;
        node) printf '%s\n' cert-node ;;
        rust) printf '%s\n' cert-rust ;;
        java) printf '%s\n' cert-java ;;
        kotlin) printf '%s\n' cert-kotlin ;;
        ruby) printf '%s\n' cert-ruby ;;
        csharp) printf '%s\n' cert-csharp ;;
        php) printf '%s\n' cert-php ;;
        swift) printf '%s\n' cert-swift ;;
        scala) printf '%s\n' cert-scala ;;
        elixir) printf '%s\n' cert-elixir ;;
        clojure) printf '%s\n' cert-clojure ;;
        haskell) printf '%s\n' cert-haskell ;;
        spa) printf '%s\n' cert-spa ;;
        *) return 1 ;;
    esac
}

http_check() {
    local container="$1"
    local expected="$2"
    local log_file="$3"
    local port_line=""
    local host_port=""
    local body=""
    local health=""
    local i=0
    : > "$log_file"
    port_line="$(docker port "$container" 8080/tcp 2>/dev/null | awk -F: 'NF > 1 { print $NF; exit }' || true)"
    host_port="${port_line##*:}"
    [ -n "$host_port" ] || return 1
    while [ "$i" -lt "$HTTP_RETRIES" ]; do
        if [ "$(docker inspect --format '{{.State.Running}}' "$container" 2>/dev/null || true)" != "true" ]; then
            return 1
        fi
        if body="$(curl -fsS --max-time 5 "http://${HTTP_HOST}:${host_port}/" 2>>"$log_file")" && [[ "$body" == *"$expected"* ]]; then
            printf 'root=%s\n' "$body" >> "$log_file"
            if health="$(curl -fsS --max-time 5 "http://${HTTP_HOST}:${host_port}/health" 2>>"$log_file")" && [[ "$health" == *ok* ]]; then
                printf 'health=%s\n' "$health" >> "$log_file"
                return 0
            fi
        fi
        i=$((i + 1))
        sleep 1
    done
    return 1
}

cli_check() {
    local image="$1"
    local target="$2"
    local expected="$3"
    local log_file="$4"
    local -a command
    if [ "$target" = "php" ]; then
        command=(docker run --rm "$image" php /var/www/html/cli.php)
    else
        command=(docker run --rm -e CERT_CLI=1 "$image")
    fi
    timeout "$CLI_TIMEOUT" "${command[@]}" > "$log_file" 2>&1 || return 1
    grep -Fq "$expected" "$log_file"
}

nonroot_check() {
    local image="$1"
    local container="$2"
    local log_file="$3"
    local image_user=""
    local container_user=""
    image_user="$(docker image inspect --format '{{.Config.User}}' "$image" 2>/dev/null || true)"
    printf 'image_user=%s\n' "$image_user" > "$log_file"
    case "$image_user" in
        ""|null|0|root|0:*|root:*) return 1 ;;
    esac
    if [ -n "$container" ]; then
        container_user="$(docker inspect --format '{{.Config.User}}' "$container" 2>/dev/null || true)"
        printf 'container_user=%s\n' "$container_user" >> "$log_file"
        case "$container_user" in
            ""|null|0|root|0:*|root:*) return 1 ;;
        esac
    fi
    timeout "$CLI_TIMEOUT" docker run --rm --entrypoint /bin/sh "$image" -c 'test "$(id -u)" -ne 0' >> "$log_file" 2>&1
}

remove_target() {
    local container="$1"
    local image="$2"
    docker rm -f -v "$container" >/dev/null 2>&1 || true
    docker image rm -f "$image" >/dev/null 2>&1 || true
}

run_target() {
    local target="$1"
    local index="$2"
    local dir="$TARGET_ROOT/$target"
    local image="certify/$target:$RUN_ID"
    local container="certify-$target-$RUN_ID"
    local kind=""
    local expected=""
    local failed=0
    mkdir -p "$dir" || return 0
    CONTAINERS+=("$container")
    IMAGES+=("$image")
    GEN_RESULT[$index]=SKIP
    BUILD_RESULT[$index]=SKIP
    RUN_RESULT[$index]=SKIP
    CHECK_RESULT[$index]=SKIP
    NONROOT_RESULT[$index]=SKIP
    RESULT[$index]=FAIL

    if ! kind="$(target_kind "$target")" || ! expected="$(target_expected "$target")"; then
        GEN_RESULT[$index]=FAIL
        printf '%-9s metadata failure\n' "$target"
        remove_target "$container" "$image"
        FAILURES=$((FAILURES + 1))
        return 0
    fi

    if ! write_fixture "$target" "$dir"; then
        GEN_RESULT[$index]=FAIL
        failed=1
        printf '%-9s fixture failure\n' "$target"
    fi

    if [ "$failed" -eq 0 ]; then
        if (
            cd "$dir" || exit 1
            unset PORT HEALTH STOPSIGNAL EXTRA_COPY EXTRA_RUN EXTRA_DIRECTIVES
            export PORT=8080
            export SKIP_CHECKS=1
            if [ "$kind" = "http" ]; then
                export HEALTH=/health
            else
                unset HEALTH
            fi
            if [ -n "$CERTIFY_CONFIG" ]; then
                cp "$CERTIFY_CONFIG" "$dir/dockerfile.yaml"
            fi
            timeout "$GEN_TIMEOUT" bash "$GENERATOR" --no-dockerfile-2
        ) > "$dir/generate.log" 2>&1 && [ -s "$dir/Dockerfile-1" ] \
            && grep -q '^FROM ' "$dir/Dockerfile-1" \
            && grep -q '^USER ' "$dir/Dockerfile-1" \
            && grep -q '^EXPOSE ' "$dir/Dockerfile-1"; then
            GEN_RESULT[$index]=PASS
        else
            GEN_RESULT[$index]=FAIL
            failed=1
            printf '%-9s generation failure (see %s/generate.log)\n' "$target" "$dir"
        fi
    fi

    if [ "$failed" -eq 0 ]; then
        if timeout "$BUILD_TIMEOUT" docker build "${BUILD_FLAGS[@]}" -t "$image" -f "$dir/Dockerfile-1" "$dir" > "$dir/build.log" 2>&1; then
            BUILD_RESULT[$index]=PASS
        else
            BUILD_RESULT[$index]=FAIL
            failed=1
            printf '%-9s build failure (see %s/build.log)\n' "$target" "$dir"
        fi
    fi

    if [ "$failed" -eq 0 ]; then
        if [ "$kind" = "http" ]; then
            if docker run -d --name "$container" -p "${PUBLISH_HOST}::8080" "$image" > "$dir/run.log" 2>&1; then
                sleep 1
                if [ "$(docker inspect --format '{{.State.Running}}' "$container" 2>/dev/null || true)" = "true" ]; then
                    RUN_RESULT[$index]=PASS
                else
                    docker logs "$container" > "$dir/run.log" 2>&1 || true
                    RUN_RESULT[$index]=FAIL
                    failed=1
                    printf '%-9s container exited (see %s/run.log)\n' "$target" "$dir"
                fi
            else
                RUN_RESULT[$index]=FAIL
                failed=1
                printf '%-9s run failure (see %s/run.log)\n' "$target" "$dir"
            fi
        else
            if docker run -d --name "$container" "$image" > "$dir/run.log" 2>&1; then
                sleep 1
                if [ "$(docker inspect --format '{{.State.Running}}' "$container" 2>/dev/null || true)" = "true" ]; then
                    RUN_RESULT[$index]=PASS
                else
                    docker logs "$container" > "$dir/run.log" 2>&1 || true
                    RUN_RESULT[$index]=FAIL
                    failed=1
                    printf '%-9s container exited (see %s/run.log)\n' "$target" "$dir"
                fi
            else
                RUN_RESULT[$index]=FAIL
                failed=1
                printf '%-9s run failure (see %s/run.log)\n' "$target" "$dir"
            fi
        fi
    fi

    if [ "$failed" -eq 0 ]; then
        if [ "$kind" = "http" ]; then
            if http_check "$container" "$expected" "$dir/http.log"; then
                CHECK_RESULT[$index]=PASS
            else
                CHECK_RESULT[$index]=FAIL
                failed=1
                printf '%-9s HTTP check failure (see %s/http.log)\n' "$target" "$dir"
            fi
        else
            if cli_check "$image" "$target" "$expected" "$dir/cli.log"; then
                CHECK_RESULT[$index]=PASS
            else
                CHECK_RESULT[$index]=FAIL
                failed=1
                printf '%-9s CLI check failure (see %s/cli.log)\n' "$target" "$dir"
            fi
        fi
    fi

    if [ "${BUILD_RESULT[$index]}" = "PASS" ]; then
        if nonroot_check "$image" "$container" "$dir/nonroot.log"; then
            NONROOT_RESULT[$index]=PASS
        else
            NONROOT_RESULT[$index]=FAIL
            failed=1
            printf '%-9s non-root check failure (see %s/nonroot.log)\n' "$target" "$dir"
        fi
    fi

    if [ "$failed" -eq 0 ]; then
        RESULT[$index]=PASS
    else
        RESULT[$index]=FAIL
        FAILURES=$((FAILURES + 1))
    fi
    remove_target "$container" "$image"
    return 0
}

GEN_RESULT=()
BUILD_RESULT=()
RUN_RESULT=()
CHECK_RESULT=()
NONROOT_RESULT=()
RESULT=()
for index in "${!TARGETS[@]}"; do
    run_target "${TARGETS[$index]}" "$index"
done

printf '\nCERTIFICATION MATRIX\n'
printf '%-10s %-8s %-8s %-8s %-8s %-8s %-8s\n' TARGET GEN BUILD RUN CHECK NONROOT RESULT
for index in "${!TARGETS[@]}"; do
    printf '%-10s %-8s %-8s %-8s %-8s %-8s %-8s\n' \
        "${TARGETS[$index]}" "${GEN_RESULT[$index]}" "${BUILD_RESULT[$index]}" \
        "${RUN_RESULT[$index]}" "${CHECK_RESULT[$index]}" "${NONROOT_RESULT[$index]}" \
        "${RESULT[$index]}"
done
printf '\ntotal=%d passed=%d failed=%d\n' "${#TARGETS[@]}" "$(( ${#TARGETS[@]} - FAILURES ))" "$FAILURES"
if [ "$FAILURES" -eq 0 ]; then
    printf 'CERTIFICATION OK\n'
else
    printf 'CERTIFICATION FAILED\n'
fi
[ "$FAILURES" -eq 0 ]
