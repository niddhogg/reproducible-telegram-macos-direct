#!/bin/bash
# Rebuild the C frameworks that the store took from an old cache, with an OLD Xcode, keeping a 26.2-style stamp so that
# repro-build.sh (Xcode 26.2) treats them as up to date (the shipped libraries are consistent with such a stale cache).
# usage: oldlibs.sh /Applications/Xcode_15.2.app [LIB ...]   (default libs: OpenH264 OpenSSL libopus libvpx mozjpeg libwebp dav1d)
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
XAPP=$1; shift
LIBS=${*:-"OpenH264 OpenSSL libopus libvpx mozjpeg libwebp dav1d"}
RUSTUP_HOME=${RUSTUP_HOME:-$HOME/.rustup}; CARGO_BIN=${CARGO_BIN:-$HOME/.cargo/bin}
export HOME=/Users/mikerenoir CI=true CMAKE_POLICY_VERSION_MINIMUM=3.5 TELEGRAM_CACHE_NAMESPACE=Stable
export RUSTUP_HOME
export PATH="$here/tools/local/bin:/usr/local/bin:$CARGO_BIN:/usr/bin:/bin:/usr/sbin:/sbin"
# nasm 2.16.03 for the x86 assembly of dav1d (Telegram's dav1d was assembled by it; nasm 3.02 gives other code in
# itx16_avx2/itx16_sse). Made absolute, because the builds run in other folders: a relative entry in PATH would be
# skipped silently and the nasm 3.02 of tools/local would be used instead.
NASM_DIR=$(cd "${NASM_DIR:-$here/tools/nasm-2.16.03/bin}" && pwd)
"$NASM_DIR/nasm" -v | grep -q '^NASM version 2\.16\.03 ' || { echo "$NASM_DIR/nasm is not nasm 2.16.03 (see tools.sh)"; exit 1; }
export PATH="$NASM_DIR:$PATH"
ROOT_DIR=/Users/mikerenoir/build-Stable/telegrammacos
cd "$ROOT_DIR"
. "$ROOT_DIR/buildbox/cache-paths.sh"; telegram_configure_caches "$ROOT_DIR"
. "$ROOT_DIR/scripts/framework-inputs.sh"
STAMP_XCODE="$(DEVELOPER_DIR=/Applications/Xcode_26.2.app/Contents/Developer xcodebuild -version | tr '\n' ' ')"
export DEVELOPER_DIR="$XAPP/Contents/Developer"
echo "building with: $(xcodebuild -version | tr '\n' ' ') ; stamp as: $STAMP_XCODE"
STAMP_CACHE="$(mktemp -d)"; trap 'rm -rf "$STAMP_CACHE"' EXIT
name_of() { case "$1" in OpenSSL) echo OpenSSLEncryption;; mozjpeg) echo Mozjpeg;; *) echo "$1";; esac; }
for LIB in OpenH264 OpenSSL libopus libvpx mozjpeg libwebp dav1d ffmpeg webrtc; do
    FRAMEWORK_XCODE_VERSION="$STAMP_XCODE" framework_stamp "$ROOT_DIR" "$LIB" "$STAMP_CACHE" > "$STAMP_CACHE/$LIB"
done
for LIB in $LIBS; do
    FWNAME=$(name_of "$LIB")
    BUILD_DIR="$(framework_build_dir "$ROOT_DIR" "$LIB")"
    PROJECT_DIR="$(framework_project_dir "$ROOT_DIR" "$LIB")"
    echo "== $LIB ($FWNAME) in $PROJECT_DIR"
    mkdir -p "$here/fw26-stable"
    if [ -d "$BUILD_DIR" ] && [ ! -d "$here/fw26-stable/$LIB-build" ]; then mv "$BUILD_DIR" "$here/fw26-stable/$LIB-build"; else rm -rf "$BUILD_DIR"; fi
    framework_reset_outputs "$ROOT_DIR" "$LIB"
    # Xcode keeps the environment of a script phase in its build data: without this, dav1d's meson would run with the
    # PATH of step 2's framework build and take nasm 3.02 instead of NASM_DIR's 2.16.03.
    rm -rf "$TELEGRAM_FRAMEWORK_DERIVED_DATA_PATH/$LIB"
    xcrun xcodebuild build -project "$PROJECT_DIR/$FWNAME.xcodeproj" -configuration Release BUILD_LIBRARY_FOR_DISTRIBUTION=YES \
        -scheme "$FWNAME" -derivedDataPath "$TELEGRAM_FRAMEWORK_DERIVED_DATA_PATH/$LIB" -destination 'generic/platform=macOS' \
        > "$here/logs-stable/oldlibs-$LIB.log" 2>&1 || { echo "FAILED $LIB"; tail -20 "$here/logs-stable/oldlibs-$LIB.log"; exit 1; }
    framework_outputs_present "$ROOT_DIR" "$LIB" && framework_outputs_consistent "$ROOT_DIR" "$LIB" || { echo "outputs missing $LIB"; exit 1; }
    if [ "$LIB" = dav1d ]; then
        grep -q "Program nasm found: YES ($NASM_DIR/nasm)" "$BUILD_DIR/x86_64/meson-logs/meson-log.txt" \
            || { echo "dav1d was not assembled with $NASM_DIR/nasm"; exit 1; }
        echo "   dav1d x86 assembly: nasm 2.16.03"
    fi
    cp "$STAMP_CACHE/$LIB" "$BUILD_DIR/.framework-stamp"
    echo "   ok"
done
