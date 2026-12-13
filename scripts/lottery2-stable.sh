#!/bin/bash
# Parallel lottery: run the same one-file compile job N times (P at once), keep distinct objects, report each variant's FUNCTION size.
# usage: lottery2-stable.sh MODULE File.swift N P 'function pattern'      
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
mod="$1"; file="$2"; n="$3"; p="$4"; pat="$5"
arch=${ARCH:-arm64}; sfx=""; [ "$arch" = arm64 ] || sfx="-$arch"
base="${file%.swift}"; tmp="$here/dec-stable/lottery$sfx/tmp-$base"; mkdir -p "$tmp"
# one compile writes the job file; if it fails (or the log has no job for the file), stop: an old job would be reused
out=$("$here/onefile2-stable.sh" "$mod" "$file" "$here/cmp/Telegram-direct-arm64" 2>&1) || { printf '%s\n' "$out" | tail -3; rm -rf "$tmp"; exit 1; }
cmd=$(cat "$here/dec-stable/_job2_$mod$sfx.cmd")
export DEVELOPER_DIR=/Applications/Xcode_26.2.app/Contents/Developer SOURCE_DATE_EPOCH=1796051901 HOME=/Users/mikerenoir
cd /Users/mikerenoir/build-Stable/telegrammacos
printf '%s\n' "$cmd" | sed "s#$here/dec-stable/obj2$sfx/$base.o#$tmp/$base.\$1.o#" > "$tmp/run.sh"
seq 1 "$n" | xargs -P "$p" -I{} bash "$tmp/run.sh" {} > /dev/null 2>&1
cd "$here"
for f in "$tmp"/$base.*.o; do h=$(python3 "$here/texthash.py" "$f" | cut -d' ' -f1); [ -e "dec-stable/lottery$sfx/$base.$h.o" ] || cp "$f" "dec-stable/lottery$sfx/$base.$h.o"; echo "$h"; done | sort | uniq -c | while read c h; do
    s=""; [ "$arch" = arm64 ] && s=$(python3 objcmp.py "${STORE:-cmp/Telegram-direct-arm64}" "dec-stable/lottery/$base.$h.o" --all 2>&1 | grep -F -- "$pat" | head -1 | cut -c1-12)
    echo "$c	$s	$h"
done
rm -rf "$tmp"
