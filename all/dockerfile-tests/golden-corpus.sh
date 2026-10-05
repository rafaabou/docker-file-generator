#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
CORPUS_DIR="${1:-$SCRIPT_DIR/golden}"

case "$CORPUS_DIR" in
    /|/home|/home/antix|/home/antix/explain)
        printf 'refusing unsafe corpus path: %s\n' "$CORPUS_DIR" >&2
        exit 2
        ;;
esac

rm -rf "$CORPUS_DIR"
mkdir -p "$CORPUS_DIR"
GOLDEN_DIR="$CORPUS_DIR" bash "$SCRIPT_DIR/run-all.sh"
[ -s "$CORPUS_DIR/manifest.tsv" ]
printf 'GOLDEN CORPUS READY: %s\n' "$CORPUS_DIR/manifest.tsv"