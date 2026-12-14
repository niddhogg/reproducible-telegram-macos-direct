#!/bin/bash
# Manifest of our Telegram for Mac 13.3.0 DIRECT build (final-stable/Telegram.app, Stable channel) with the entitlements from the project's files, then
# check the osx.telegram.org download against it. usage: mac-manifest.sh VERIFY_PY OUT_DIR
set -euo pipefail
cd "$(dirname "$0")"
V=$1; OUT=$2
SRC=/Users/mikerenoir/src/telegrammacos
X=Contents/XPCServices
SX=Contents/PlugIns/TelegramShare.appex/Contents/XPCServices
set -- --entitlements "Contents/MacOS/Telegram=$SRC/Telegram-Mac/Telegram-Mac.entitlements" \
       --entitlements "Contents/PlugIns/TelegramShare.appex/Contents/MacOS/TelegramShare=$SRC/TelegramShare/TelegramShare.entitlements"
for s in ImageDecodeService LottieRenderService; do
  set -- "$@" --entitlements "$SX/$s.xpc/Contents/MacOS/$s=$SRC/Telegram-Mac/$s/$s.entitlements"
done
for s in CallsMediaHelper CodeHighlightService DocumentFastService DocumentRecognitionService DocumentService ImageDecodeService \
         LottieRenderService MediaDecodeService MediaDecodeStandbyService ModelPreviewService WidgetService; do
  set -- "$@" --entitlements "$X/$s.xpc/Contents/MacOS/$s=$SRC/Telegram-Mac/$s/$s.entitlements"
done
python3 -I "$V" manifest final-stable/Telegram.app -o "$OUT/telegram-macos-13.3.0-direct-manifest.json" --team 6N38VWS5BX \
  --source 'telegram-macos 7dde3d61f186f17a62daf8cefd0a431f800992e8 + telegram-ios 30eae38cf988f4c560f4b9e5c9401ef0b0bc530d (public) + six core files written by us to match the shipped app (the release pins f58daae7060b, not found on GitHub); site download (Stable); recipe: reproducible-telegram-macos-direct' "$@"
python3 -I "$V" check direct/d1333/Telegram.app --team 6N38VWS5BX --manifest "$OUT/telegram-macos-13.3.0-direct-manifest.json" \
  > "$OUT/telegram-macos-13.3.0-direct-check.txt" 2>&1 && echo MATCH || { echo "NO MATCH (details: the check file)"; exit 1; }
