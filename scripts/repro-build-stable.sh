#!/bin/bash
# Rebuild Telegram for macOS 13.3.0 (283611) the way buildbox/build-mac.sh Stable does (the build on osx.telegram.org, Developer ID) on their CI, but:
#   - the source is /Users/mikerenoir/src/telegrammacos (telegram-macos 7dde3d61f1 + PUBLIC telegram-ios 30eae38cf9);
#   - HOME=/Users/mikerenoir and the build lands in /Users/mikerenoir/build-Stable/telegrammacos, as in the store binary;
#   - Xcode 26.2 (17C52) through DEVELOPER_DIR; tools from ./tools/local/bin (versions in tools.sh);
#   - no code signing (Apple re-signs the store copy; we compare code).
# usage: repro-build.sh [frameworks|archive|all]
set -euo pipefail
WORK=$(cd "$(dirname "$0")" && pwd)
step=${1:-all}

# rustup and cargo of the user who runs this (read before HOME becomes the CI user's home)
RUSTUP_HOME=${RUSTUP_HOME:-$HOME/.rustup}; CARGO_BIN=${CARGO_BIN:-$HOME/.cargo/bin}
export HOME=/Users/mikerenoir
export CI=true
export LANG=en_US.UTF-8 LC_ALL=en_US.UTF-8
export DEVELOPER_DIR=/Applications/Xcode_26.2.app/Contents/Developer
export RUSTUP_HOME
export CMAKE_POLICY_VERSION_MINIMUM=3.5
export TELEGRAM_CACHE_NAMESPACE=Stable
# __DATE__/__TIME__ in lean-runtime/mimalloc/src/options.c: the direct Stable build ran on Nov 30 2026 15:18:21 (string in SharedCore)
export SOURCE_DATE_EPOCH=${SOURCE_DATE_EPOCH:-1796051901}
export PATH="$WORK/tools/local/bin:$CARGO_BIN:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"

SRC=/Users/mikerenoir/src/telegrammacos
CPPATH=$HOME/build-Stable
PROJECT=$CPPATH/telegrammacos
LOGDIR=$WORK/logs-stable
mkdir -p "$LOGDIR"

xcodebuild -version
swift --version 2>&1 | head -1
cmake --version | head -1; nasm --version; meson --version; ninja --version; python3 --version; cargo --version

. "$SRC/buildbox/cache-paths.sh"
telegram_configure_caches "$SRC" "$CPPATH"

if [ "$step" = frameworks ] || [ "$step" = all ]; then
    sh "$SRC/buildbox/sync-source.sh" "$SRC" "$PROJECT"
    cd "$PROJECT"
    find "$CPPATH" -mindepth 1 -maxdepth 1 ! -name telegrammacos -exec rm -rf {} +
    python3 "$SRC/buildbox/configure-update-feed.py" Telegram-Mac/Info.plist
    echo "== frameworks (log: $LOGDIR/frameworks.log)"
    sh scripts/configure_frameworks.sh > "$LOGDIR/frameworks.log" 2>&1 || { tail -80 "$LOGDIR/frameworks.log"; exit 1; }
    grep -E '^(framework-stamp:|build-timing:)' "$LOGDIR/frameworks.log" || true
fi

if [ "$step" = archive ] || [ "$step" = all ]; then
    cd "$PROJECT"
    cmp -s configurations/Stable.xcconfig Telegram-Mac/Release.xcconfig || cp configurations/Stable.xcconfig Telegram-Mac/Release.xcconfig
    SOURCE_ROOT_LOGICAL=$(pwd)
    SOURCE_ROOT_PHYSICAL=$(pwd -P)
    PATH_PREFIX_MAP="-fmacro-prefix-map=$SOURCE_ROOT_LOGICAL=telegrammacos"
    if [ "$SOURCE_ROOT_PHYSICAL" != "$SOURCE_ROOT_LOGICAL" ]; then
        PATH_PREFIX_MAP="$PATH_PREFIX_MAP -fmacro-prefix-map=$SOURCE_ROOT_PHYSICAL=telegrammacos"
    fi
    PATH_PREFIX_MAP="$PATH_PREFIX_MAP -fmacro-prefix-map=$HOME=~"
    echo "== archive (log: $LOGDIR/xcodebuild.log.archive)"
    bash buildbox/archive-release.sh "$LOGDIR/xcodebuild.log" STABLE ../telegrammacos.xcarchive "$LOGDIR/sharedcore-exports" \
        "SWIFT_UPCOMING_FEATURE_CONCISE_MAGIC_FILE=YES" "OTHER_CFLAGS=\$(inherited) $PATH_PREFIX_MAP" \
        "CODE_SIGN_IDENTITY=-" "CODE_SIGNING_REQUIRED=NO" "CODE_SIGNING_ALLOWED=NO" "DEVELOPMENT_TEAM=" "PROVISIONING_PROFILE_SPECIFIER="
    echo "== done: $CPPATH/telegrammacos.xcarchive"
fi
