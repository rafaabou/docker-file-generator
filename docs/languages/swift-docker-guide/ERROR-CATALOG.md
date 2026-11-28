# ERROR CATALOG — Swift (full)
## BUILD: tools-version vs builder tag (5.9 code usually builds on 5.10
## builder; reverse breaks — Step 2); Package.resolved missing (deps drift
## between builds → commit it, COPY it, Step 3); systemLibrary without
## libX-dev (C target fails to compile → Step 7 install lines); macOS-only
## APIs (compiles on Mac, fails on Linux builder → Step 10 Linux check!).
## RUNTIME: openssl/ca-certificates missing (NIO TLS clients die — Step 6
## pair); 8080 confusion; unmapped health (Vapor has no actuator — map it
## in routes or delete the block); Foundation behavior drift (dates/numbers
## format differently on corelibs — test on Linux, Step 10).
