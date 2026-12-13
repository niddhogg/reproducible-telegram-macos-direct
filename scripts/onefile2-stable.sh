#!/bin/bash
# Compile ONE source file of any Swift module exactly as the archive build does (arm64) and compare with a store binary.
# usage: onefile2-stable.sh MODULE FileName.swift STORE_THIN [--all]
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
mod="$1"; file="$2"; store="$3"; shift 3 || true
arch=${ARCH:-arm64}; sfx=""; [ "$arch" = arm64 ] || sfx="-$arch"
export DEVELOPER_DIR=/Applications/Xcode_26.2.app/Contents/Developer SOURCE_DATE_EPOCH=1796051901
mkdir -p "$here/dec-stable/obj2$sfx"
jobs="$here/dec-stable/$mod-$arch.jobs"
if [ ! -s "$jobs" ]; then
    grep -m1 "builtin-SwiftDriver -- .*-module-name $mod .*$arch-apple" "$here/logs-stable/xcodebuild.log.archive" | sed 's/.*builtin-SwiftDriver -- //' \
        | sed -e 's/ -enable-batch-mode//; s/ -incremental//' > "$here/dec-stable/$mod-$arch.swiftc.args"
    (cd /Users/mikerenoir/build-Stable/telegrammacos && HOME=/Users/mikerenoir eval "$(cat "$here/dec-stable/$mod-$arch.swiftc.args") -###") > "$jobs" 2>&1
fi
line=$(grep -n -- "-primary-file [^ ]*/$file " "$jobs" | head -1 | cut -d: -f1)
[ -n "$line" ] || { echo "no job for $file"; exit 1; }
sed -n "${line}p" "$jobs" > "$here/dec-stable/_job_$mod$sfx.cmd"
out="$here/dec-stable/obj2$sfx/${file%.swift}.o"
python3 - "$here/dec-stable/_job_$mod$sfx.cmd" "$out" > "$here/dec-stable/_job2_$mod$sfx.cmd" <<'PY'
import shlex, sys
a = shlex.split(open(sys.argv[1]).read()); keep = []; i = 0
while i < len(a):
    x = a[i]
    if x == '-o': keep += ['-o', sys.argv[2]]; i += 2; continue
    if x in ('-emit-dependencies-path', '-emit-reference-dependencies-path', '-serialize-diagnostics-path', '-index-store-path',
             '-emit-module-path', '-emit-module-doc-path', '-emit-module-source-info-path', '-emit-objc-header-path',
             '-emit-const-values-path', '-index-unit-output-path'):
        i += 2; continue
    keep.append(x); i += 1
print(' '.join(shlex.quote(x) for x in keep))
PY
(cd /Users/mikerenoir/build-Stable/telegrammacos && HOME=/Users/mikerenoir eval "$(cat "$here/dec-stable/_job2_$mod$sfx.cmd")")
[ "$arch" = arm64 ] && python3 "$here/objcmp.py" "$store" "$out" "$@" || echo "$out"
