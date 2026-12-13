#!/bin/bash
# Build final-stable/Telegram.app = the Stable (direct, osx.telegram.org) archive app with the relinked binaries (final-stable/bin), the regenerated Metadata.appintents,
# then compare with the direct download (13.3.0 283611) (macdiff.py).
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
A=/Users/mikerenoir/build-Stable/telegrammacos.xcarchive/Products/Applications/Telegram.app
F=$here/final-stable/Telegram.app
rm -rf "$F"; ditto "$A" "$F"
C=$F/Contents
# the direct build keeps Sparkle and its delta helper
put() { [ -f "$here/final-stable/bin/$1" ] && { cp "$here/final-stable/bin/$1" "$C/$2"; echo "put $1 -> $2"; } || echo "skip $1 (not relinked)"; }
put Telegram MacOS/Telegram
put SharedCore Frameworks/SharedCore.framework/Versions/A/SharedCore
put TelegramShare PlugIns/TelegramShare.appex/Contents/MacOS/TelegramShare
for s in ImageDecodeService LottieRenderService; do put $s XPCServices/$s.xpc/Contents/MacOS/$s; put $s PlugIns/TelegramShare.appex/Contents/XPCServices/$s.xpc/Contents/MacOS/$s; done
put TelegramUpdateDelta Helpers/TelegramUpdateDelta
put Sparkle Frameworks/Sparkle.framework/Versions/B/Sparkle
put Autoupdate Frameworks/Sparkle.framework/Versions/B/Autoupdate
put Updater Frameworks/Sparkle.framework/Versions/B/Updater.app/Contents/MacOS/Updater
for s in CallsMediaHelper CodeHighlightService DocumentFastService DocumentRecognitionService DocumentService MediaDecodeService MediaDecodeStandbyService ModelPreviewService WidgetService; do put $s XPCServices/$s.xpc/Contents/MacOS/$s; done
m=$(ls -d "$here"/final-stable/appintents/*/Metadata.appintents 2>/dev/null | head -1 || true)
[ -n "$m" ] || { echo "no final-stable/appintents/N/Metadata.appintents: run appintents-stable.py until it prints MATCH"; exit 1; }
rm -rf "$C/Resources/Metadata.appintents"; cp -R "$m" "$C/Resources/Metadata.appintents"; echo "put Metadata.appintents"
c="$here/final-stable/actool/best/Assets.car"
if [ -f "$c" ]; then cp "$c" "$C/Resources/Assets.car"; echo "put Assets.car (actool rerun; random temp rendition names stay ours)"
else echo "kept the archive's Assets.car (no actool-stable.py rerun; it differs by actool's random names either way)"; fi
python3 "$here/macdiff.py" "$here/direct/d1333/Telegram.app" "$F" > "$here/cmp/final-stable-macdiff.txt" 2>&1 || true
head -3 "$here/cmp/final-stable-macdiff.txt"; grep -v "^CODE=\|^ONLY-STORE .*CodeResources\|^skip" "$here/cmp/final-stable-macdiff.txt" | sed -n '4,60p' | cut -c1-220
