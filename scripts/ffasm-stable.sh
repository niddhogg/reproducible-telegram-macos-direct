#!/bin/bash
# Assemble ffmpeg's libavutil/aarch64/tx_float_neon.S like the build does, with the patched gas-preprocessor copy
# (GASPP_LITERAL_ORDER fixes the literal pool order). usage: ffasm.sh OUT.o   (env GASPP_LITERAL_ORDER / GASPP_DUMP_LITERALS)
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); out=$1
export DEVELOPER_DIR=/Applications/Xcode_26.2.app/Contents/Developer GASPP_FIX_XCODE5=1
FF=/Users/mikerenoir/build-Stable/telegrammacos/submodules/telegram-ios/submodules/ffmpeg/Sources/FFMpeg/ffmpeg-8.1.2
cd /Users/mikerenoir/build-Stable/telegrammacos/core-xprojects/ffmpeg/build/scratch/arm64
"$here/tools/gaspp/gas-preprocessor-order.pl" -arch aarch64 -- xcrun -sdk macosx clang -I. -Isrc/ -D_ISOC11_SOURCE -D_FILE_OFFSET_BITS=64 -D_LARGEFILE_SOURCE -I$FF/compat/dispatch_semaphore -DPIC -I$FF/compat/stdbit -DZLIB_CONST -DCONFIG_SAFE_BITSTREAM_READER=1 -arch arm64 -mmacosx-version-min=10.13 -fPIC -Qunused-arguments -c -o "$out" src/libavutil/aarch64/tx_float_neon.S
