#!/usr/bin/env bash
# check-guide-pdf.sh - detect drift between USER-GUIDE.md and USER-GUIDE.pdf
#
# Renders the Markdown into a throwaway PDF and compares extracted text with
# the committed PDF. Text is compared because PDF bytes embed a timestamp.
#
# Usage: bash docs/check-guide-pdf.sh
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
command -v pdftotext >/dev/null 2>&1 || { printf 'pdftotext not found (install poppler-utils)\n' >&2; exit 1; }
[ -s "$ROOT/USER-GUIDE.pdf" ] || { printf 'missing %s/USER-GUIDE.pdf\n' "$ROOT" >&2; exit 1; }

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
mkdir -p "$TMP/docs"
cp "$ROOT/USER-GUIDE.md" "$TMP/USER-GUIDE.md"
cp "$ROOT/docs/user-guide.css" "$TMP/docs/user-guide.css"
cp "$ROOT/docs/build-guide-pdf.sh" "$TMP/docs/build-guide-pdf.sh"

bash "$TMP/docs/build-guide-pdf.sh" >/dev/null
pdftotext "$TMP/USER-GUIDE.pdf" "$TMP/fresh.txt"
pdftotext "$ROOT/USER-GUIDE.pdf" "$TMP/committed.txt"
diff -u "$TMP/committed.txt" "$TMP/fresh.txt"
printf 'USER-GUIDE.pdf MATCHES USER-GUIDE.md\n'
