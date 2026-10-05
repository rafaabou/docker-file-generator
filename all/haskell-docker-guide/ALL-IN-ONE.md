# HASKELL DOCKER GUIDE — ALL IN ONE
# RECON: stack.yaml vs cabal (+hpack note) → executable NAME (local find
# proof — NEVER guess the path!) → resolver→GHC pin → 8080 (Serving log) +
# mapped health → ldd ritual (EACH lib = install line!) → TLS? → data-files
# (embed vs beside-binary!) → tests → RTS threads (+RTS -N!) → snapshot warmth.
# TEMPLATES: STACK-DOCKERFILE (--copy-bins forced path), CABAL-DOCKERFILE
# (installdir + find ritual).
# IGNORE: .stack-work/, dist-newstyle/, tests; KEEP cards + sources.
# VERIFY: 12 binary steps + ldd + data-files + RTS proofs.
# ERRORS: resolver mismatch, guessed path, dist-newstyle maze, hpack edit
# target, snapshots, libgmp, TLS, data-files, single-thread waste, 8080.
