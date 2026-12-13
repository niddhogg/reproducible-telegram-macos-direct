#!/bin/bash
# pick-direct.sh FILE MODULE BUILD_SUBDIR CANDIDATE... : pick a variant of FILE (arm64) matching the direct binary.
# With SANITY=1 checks the linked file against our own binary instead (must MATCH).
here="$(cd "$(dirname "$0")" && pwd)"; S=${PICK_TMP:-$here/tmp}; mkdir -p "$S"   # keeps a thin copy of our binary between calls
AS=/Users/mikerenoir/Library/Caches/TelegramCI/Stable/DerivedData/Build/Intermediates.noindex/ArchiveIntermediates/Release
f="$1"; mod="$2"; sub="$3"; shift 3
L=$AS/IntermediateBuildFilesPath/$sub/Objects-normal/arm64/$f.o
[ -f $S/ours-tg-arm64 ] || lipo -thin arm64 "$here/final-stable/bin/Telegram" -output $S/ours-tg-arm64
ref="$here/cmp/Telegram-direct-arm64"; [ -n "$SANITY" ] && { ref=$S/ours-tg-arm64; set -- "$L"; }
OURS_THIN=$S/ours-tg-arm64 python3 "$here/pick-stable.py" ${VERBOSE:+-v} "$ref" "$here/final-stable/bin/arm64/Telegram" \
  "$here/logs-stable/Telegram-arm64.map" "$AS/BuildProductsPath/Release/$mod.o" "$L" "$@"
