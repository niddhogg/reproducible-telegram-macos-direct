#!/bin/bash
# Relink the Stable (direct download) build's executables like relink2.py does for the App Store build, then compare each
# with the direct copy from osx.telegram.org. usage: relink-stable.sh [NAME ...]
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd); cd "$here"
export REPRO_ARCHIVE_LOG=$here/logs-stable/xcodebuild.log.archive REPRO_EPOCH=1796051901 REPRO_FINAL=final-stable
export REPRO_STORE=$here/direct/d1333/Telegram.app
X=XPCServices
rel() {   # NAME -> path inside Contents
  case $1 in
    Telegram) echo MacOS/Telegram;;
    SharedCore) echo Frameworks/SharedCore.framework/Versions/A/SharedCore;;
    TelegramShare) echo PlugIns/TelegramShare.appex/Contents/MacOS/TelegramShare;;
    Sparkle) echo Frameworks/Sparkle.framework/Versions/B/Sparkle;;
    Autoupdate) echo Frameworks/Sparkle.framework/Versions/B/Autoupdate;;
    Updater) echo Frameworks/Sparkle.framework/Versions/B/Updater.app/Contents/MacOS/Updater;;
    TelegramUpdateDelta) echo Helpers/TelegramUpdateDelta;;
    *) echo "$X/$1.xpc/Contents/MacOS/$1";;
  esac
}
strip_of() {
  case $1 in
    SharedCore) echo "-x -S -T -D";;
    CallsMediaHelper) echo "-D -x -T";;
    Sparkle) echo "-x";;
    *) echo "-D";;
  esac
}
FFLIBS='-lavformat -lavcodec -lavutil -lswresample -lvpx -lopus -ldav1d -lz -lbz2 -liconv'
FFFW='-framework CoreVideo -framework CoreMedia -framework VideoToolbox -framework AudioToolbox'
names=${*:-"Telegram TelegramShare ImageDecodeService LottieRenderService CodeHighlightService ModelPreviewService CallsMediaHelper WidgetService DocumentService DocumentFastService DocumentRecognitionService MediaDecodeService MediaDecodeStandbyService SharedCore Sparkle Autoupdate Updater TelegramUpdateDelta"}
failed=0
for n in $names; do
  extra=(); ldextra=""
  case $n in
    # SwiftPM writes each target's -l/-framework groups in Swift Dictionary order (random per PIF generation); these
    # moves give the order found in Telegram's direct binaries (WidgetService's differs from their App Store build's)
    DocumentService|DocumentFastService|DocumentRecognitionService) extra=(--move '-lsqlite3|after|-framework IOSurface');;
    MediaDecodeService|MediaDecodeStandbyService) extra=(--move "$FFLIBS|before|$FFFW");;
    WidgetService) extra=(--move '-lz|after|-framework CoreImage');;
    SharedCore) extra=(--exports "$here/logs-stable/sharedcore-exports");;
    # Sparkle's executables were linked without the linker's ad-hoc signature (Xcode passes -no_adhoc_codesign when it
    # signs during the build, as Telegram's CI does; our unsigned build does not, and the signature's load command
    # would shift every byte after the header)
    Sparkle|Autoupdate|Updater) ldextra='-Xlinker -no_adhoc_codesign';;
  esac
  if REPRO_EXTRA_LDFLAGS="$ldextra" python3 relink2.py "$n" "$(strip_of $n)" ${extra[@]+"${extra[@]}"} > "logs-stable/relink-$n.log" 2>&1; then
    echo "$(./cmpbin.sh "$n" "$(rel $n)")"
  else
    echo "$n: relink failed: $(tail -2 logs-stable/relink-$n.log | tr '\n' ' ' | cut -c1-200)"; failed=1
    rm -f "final-stable/bin/$n"   # assemble-stable.sh must not pick up an older one
  fi
done
[ "$failed" = 0 ] || { echo "RELINK-INCOMPLETE: see logs-stable/relink-*.log"; exit 1; }
