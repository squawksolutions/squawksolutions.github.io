#!/bin/bash
#
# Regenerates images/squawk-diamond.mp4, the video that plays when the logo on
# the landing page is clicked. scripts/logo-video.py holds the scene, the
# motion and the sound; this renders it and encodes the result.
#
# Requirements: Blender 5.0 or later, ffmpeg, and the macOS system fonts.
# Usage: scripts/make-logo-video.sh [--draft FILE.mp4]
#   --draft makes a small, rough one in under a minute, for checking a change.
#
# While this runs, clicking Blender's icon may do nothing, because macOS takes
# the hidden copy for the open one: use `open -n -a Blender` instead.
#
set -euo pipefail
unset CDPATH  # otherwise cd echoes its target and corrupts the captures below

START_DIR="$PWD"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." >/dev/null 2>&1 && pwd)"
cd "$ROOT"

BLENDER="${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}"
[ -x "$BLENDER" ] || { echo "Blender not found at $BLENDER (set BLENDER to its path)" >&2; exit 1; }
command -v ffmpeg >/dev/null || { echo "ffmpeg not found" >&2; exit 1; }

OUT="images/squawk-diamond.mp4"
QUALITY="--percent 100 --samples 64"
if [ "${1:-}" = "--draft" ]; then
  [ -n "${2:-}" ] || { echo "--draft needs a file to write" >&2; exit 1; }
  case "$2" in /*) OUT="$2" ;; *) OUT="$START_DIR/$2" ;; esac
  QUALITY="--percent 40 --samples 12"
fi

setting() { sed -n "s/^$1 = \([0-9][0-9]*\).*/\1/p" scripts/logo-video.py; }
FPS="$(setting FPS)"
LAST="$(setting LAST)"
HALF=$((LAST / 2))

TMP="$(mktemp -d)"
trap 'kill $(jobs -p) 2>/dev/null || true; rm -rf "$TMP"' EXIT

run() {  # NAME ARGS...: runs the scene script, showing its output only if it fails
  local log="$TMP/$1.log"; shift
  nice "$BLENDER" -b --factory-startup --python-exit-code 1 --python scripts/logo-video.py -- "$@" \
    >"$log" 2>&1 || { tail -20 "$log" >&2; return 1; }
}

# Two halves at once: one copy of Blender leaves the graphics chip partly idle.
run sound --sound "$TMP/sound.wav"
run first --out "$TMP" --frames "0-$HALF" $QUALITY & FIRST=$!
run second --out "$TMP" --frames "$((HALF + 1))-$LAST" $QUALITY & SECOND=$!
wait $FIRST
wait $SECOND

COUNT="$(find "$TMP" -name '[0-9]*.png' | wc -l | tr -d ' ')"
[ "$COUNT" = $((LAST + 1)) ] || { echo "Expected $((LAST + 1)) frames, found $COUNT" >&2; exit 1; }

# yuv420p and faststart are what browsers need to play it, and to start early.
ffmpeg -v error -y -framerate "$FPS" -i "$TMP/%04d.png" -i "$TMP/sound.wav" \
  -vf "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p" \
  -c:v libx264 -preset veryslow -crf 19 \
  -colorspace bt709 -color_primaries bt709 -color_trc bt709 \
  -c:a aac -b:a 160k -map_metadata -1 -movflags +faststart -shortest "$OUT"
echo "Wrote $OUT"
