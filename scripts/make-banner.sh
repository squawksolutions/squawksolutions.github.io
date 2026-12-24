#!/bin/bash
#
# Regenerates the social-share card at images/og-banner.png (1200x630),
# which is referenced by the og:image / twitter:image tags in index.html.
#
# Requirements: ImageMagick 7 (`magick`) and macOS's Avenir Next font.
# Usage: scripts/make-banner.sh   (run from anywhere; paths are resolved
# relative to the repo root).
#
set -euo pipefail
unset CDPATH  # otherwise cd echoes its target and corrupts the captures below

# Resolve repo root as the parent of this script's directory.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." >/dev/null 2>&1 && pwd)"
cd "$ROOT"

AVENIR="/System/Library/Fonts/Avenir Next.ttc"
INK="#262322"      # --ink in styles.css

[ -f "$AVENIR" ] || { echo "Missing font: $AVENIR (this script expects macOS system fonts)" >&2; exit 1; }

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

# Avenir Next is one file holding many faces, and only a type map can pick one.
cat > "$TMP/type.xml" <<XML
<?xml version="1.0"?>
<typemap>
  <type name="Regular" family="Avenir Next" glyphs="$AVENIR" face="7"/>
  <type name="DemiBold" family="Avenir Next" glyphs="$AVENIR" face="2"/>
</typemap>
XML
export MAGICK_CONFIGURE_PATH="$TMP"

# The wordmark without its LLC, which would be too small to read in a link preview.
sed '/id="llc"/d' images/wordmark.svg > "$TMP/wordmark.svg"
magick -background none -density 288 "$TMP/wordmark.svg" -trim +repage -resize 504x "$TMP/wordmark.png"

# The toucan stands behind the bottom bar, its beak level with the beak in the wordmark's k.
magick images/squawky.png -resize 830x830 -crop 830x448+0+0 +repage "$TMP/toucan.png"

magick -size 1200x630 xc:white -gravity NorthWest \
  "$TMP/toucan.png" -geometry +456+110 -composite \
  "$TMP/wordmark.png" -geometry +76+146 -composite \
  -font Regular -fill "$INK" -pointsize 32 -annotate +76+418 "Apps & technology advisory" \
  -fill "$INK" -draw "rectangle 0,558 1200,630" \
  -font DemiBold -fill white -pointsize 28 -annotate +76+580 "squawksolutions.com" \
  -strip -depth 8 \
  images/og-banner.png

magick identify images/og-banner.png
