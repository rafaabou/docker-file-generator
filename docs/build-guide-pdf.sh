#!/usr/bin/env bash
# build-guide-pdf.sh - regenerate USER-GUIDE.pdf from USER-GUIDE.md
#
# pandoc renders the HTML; headless Chromium prints it to PDF. Chromium is a
# snap on some hosts, which cannot read /tmp, so the build happens inside the
# repo (.pdf-build) and is removed afterwards.
#
# Usage: bash docs/build-guide-pdf.sh
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
BUILD="$ROOT/.pdf-build"
SOURCE="$ROOT/USER-GUIDE.md"
STYLE="$ROOT/docs/user-guide.css"
TARGET="$ROOT/USER-GUIDE.pdf"

command -v pandoc >/dev/null 2>&1 || { printf 'pandoc not found\n' >&2; exit 1; }
[ -f "$SOURCE" ] || { printf 'missing %s\n' "$SOURCE" >&2; exit 1; }

CHROMIUM="${CHROMIUM:-}"
if [ -z "$CHROMIUM" ]; then
    for candidate in chromium chromium-browser google-chrome google-chrome-stable; do
        if command -v "$candidate" >/dev/null 2>&1; then
            CHROMIUM="$candidate"
            break
        fi
    done
fi
if [ -z "$CHROMIUM" ]; then
    # Playwright caches its Chromium outside PATH; newest build wins.
    CHROMIUM="$(find "${PLAYWRIGHT_BROWSERS_PATH:-$HOME/.cache/ms-playwright}" -type f -name chrome 2>/dev/null | sort -V | tail -1)"
fi
[ -n "$CHROMIUM" ] || { printf 'no chromium/chrome binary found for PDF output (set CHROMIUM=/path/to/chrome)\n' >&2; exit 1; }

rm -rf "$BUILD"
mkdir -p "$BUILD"
cp "$STYLE" "$BUILD/guide.css"
pandoc "$SOURCE" \
    --output "$BUILD/guide.html" \
    --standalone \
    --metadata title="Docker File Generator" \
    --css guide.css

"$CHROMIUM" --headless --no-sandbox --disable-gpu \
    --user-data-dir="$BUILD/profile" \
    --print-to-pdf="$BUILD/guide.pdf" \
    --no-pdf-header-footer \
    "file://$BUILD/guide.html" >/dev/null 2>&1

[ -s "$BUILD/guide.pdf" ] || { printf 'PDF generation failed\n' >&2; exit 1; }
cp "$BUILD/guide.pdf" "$TARGET"
rm -rf "$BUILD"
printf 'Wrote %s (%s bytes)\n' "$TARGET" "$(wc -c < "$TARGET")"