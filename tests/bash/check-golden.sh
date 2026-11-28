#!/usr/bin/env bash
# check-golden.sh - verify generated output against the stable golden evidence
# Usage: bash tests/bash/check-golden.sh
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd -- "$SCRIPT_DIR/../.." && pwd)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

bash "$SCRIPT_DIR/golden-corpus.sh" "$TMP/golden" >/dev/null
diff -u "$ROOT/tests/bash/golden/manifest.stable.tsv" "$TMP/golden/manifest.stable.tsv"
printf 'GOLDEN STABLE MANIFEST OK\n'
