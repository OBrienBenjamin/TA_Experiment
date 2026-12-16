#!/usr/bin/env bash
# Builds a .dmg from a folder that CONTAINS the TA_Experiment folder (app + media/ + README).
#   usage: bash installer/make_dmg.sh <folder-containing-TA_Experiment> <output.dmg>
# The user drags the TA_Experiment folder out of the disk image to Documents or the Desktop:
# the app reads media/ and writes Responses/ next to itself, so it must not run from the image.
set -euo pipefail
SRC="${1:?source folder}"
OUT="${2:?output .dmg}"
rm -f "$OUT"
hdiutil create -volname "TA_Experiment" -srcfolder "$SRC" -ov -format UDZO "$OUT"
echo "Created $OUT"
