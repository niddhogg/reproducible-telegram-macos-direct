#!/bin/bash
# Step 6: the files the compiler does not compile the same way every time (direct build).
#
# Swift 6.2.3 (Xcode 26.2) gives different machine code for some files from run to run, with the same command and the
# same source (see 13.3.0/notes/compiler-variants.md). Telegram's direct binary contains one particular variant of each.
# 13.3.0/object-hashes.txt lists every compiled object of our matching build with its texthash (texthash.py: a hash of
# the object's code and data as they reach the binary). This script:
#   1. compares every object of your archive (step 4) with that list;
#   2. for each Swift file that came out differently, compiles it again with the archive's exact command (lottery2-stable.sh),
#      2 x P runs at a time, until the listed variant comes out or MAX_TRIES compiles have run;
#   3. puts that object into the archive's intermediates (the archive's own object is kept as *.archive) and redoes the
#      module's prelink (prelink.sh with the Stable log).
# It prints, per file, what the archive had and how many compiles it took. Run it again if a file was not found: objects
# already compiled are kept in dec-stable/lottery*/ and reused.
# The arm64 ChatNeuralActivityView.o is left to step 7 (step-from-ir.sh): its step() never came out in one compile.
# If a variant does not come out in the Stable tree, the same object of the App Store tree (APPSTORE_AI, the App Store
# recipe's archive) is taken when it has the listed texthash: the compiler's choices follow address randomization, and the
# build path's length may shift them, so a tree can favour other variants (x86_64 PieChart.o: 2,400 Stable compiles, never
# Telegram's; the App Store archive gives it). Such an object holds the build path only in debug info, which texthash
# leaves out and the strip removes, so its code and data are the same bytes.
#
# usage: ./variants-stable.sh /path/to/repo/13.3.0/object-hashes.txt [MAX_TRIES]
#        (default 400 compiles per file; env P = parallel compiles, default: CPU cores)
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); cd "$here"
ref=${1:?usage: variants-stable.sh PATH/TO/13.3.0/object-hashes.txt [MAX_TRIES]}; ref=$(cd "$(dirname "$ref")" && pwd)/$(basename "$ref")
AI=/Users/mikerenoir/Library/Caches/TelegramCI/Stable/DerivedData/Build/Intermediates.noindex/ArchiveIntermediates/Release/IntermediateBuildFilesPath
max=${2:-400}; P=${P:-$(sysctl -n hw.ncpu)}; batch=$((2 * P))
APPSTORE_AI=${APPSTORE_AI:-/Users/mikerenoir/Library/Caches/TelegramCI/Appstore/DerivedData/Build/Intermediates.noindex/ArchiveIntermediates/Release/IntermediateBuildFilesPath}
[ -s logs-stable/xcodebuild.log.archive ] || { echo "no logs-stable/xcodebuild.log.archive: run step 4 first"; exit 1; }
mkdir -p dec-stable
export REPRO_ARCHIVE_LOG=$here/logs-stable/xcodebuild.log.archive REPRO_EPOCH=1796051901

python3 texthash.py --check "$ref" 2> dec-stable/variants-check.sum \
  | grep -v ' NeuralActivityUI.build/Release/NeuralActivityUI.build/Objects-normal/arm64/ChatNeuralActivityView.o ' \
  > dec-stable/variants-todo.txt || true   # exits 1 when objects differ
grep -qE '^[1-9][0-9]* objects in the reference, [0-9]+ not equal$' dec-stable/variants-check.sum \
  || { echo "texthash.py --check did not finish:"; cat dec-stable/variants-check.sum; exit 1; }
echo "$(cat dec-stable/variants-check.sum) (the arm64 ChatNeuralActivityView.o is step 7)"

mods=""; missing=0
while IFS= read -r line; do
  # "differs  PATH  ours HASH  reference HASH" (a PATH may hold single spaces), or "missing  PATH", "extra    PATH"
  case $line in differs*) ;; *) echo "$line: not something a recompile can fix"; missing=1; continue;; esac
  want=${line##* }; rest=${line%  reference *}; have=${rest##* }; rel=${rest%  ours *}; rel=${rel#differs  }
  # rel = PROJECT.build/Release/MODULE.build/Objects-normal/ARCH/FILE.o
  mod=$(echo "$rel" | cut -d/ -f3); mod=${mod%.build}; arch=$(echo "$rel" | cut -d/ -f5); file=$(basename "$rel" .o)
  sfx=""; [ "$arch" = arm64 ] || sfx="-$arch"
  dst=$AI/$rel; got=dec-stable/lottery$sfx/$file.$want.o
  [ -e "$dst.archive" ] && have=$(python3 texthash.py "$dst.archive" | cut -d' ' -f1)
  tries=0
  while [ ! -e "$got" ] && [ "$tries" -lt "$max" ]; do
    ARCH=$arch ./lottery2-stable.sh "$mod" "$file.swift" "$batch" "$P" - < /dev/null >> "dec-stable/variants-$file-$arch.log" 2>&1 || true
    grep -q "^no job for" "dec-stable/variants-$file-$arch.log" 2>/dev/null && break
    tries=$((tries + batch))
  done
  from=""
  if [ ! -e "$got" ]; then
    for c in "$APPSTORE_AI/$rel" "$APPSTORE_AI/$rel.archive"; do
      [ -f "$c" ] && [ "$(python3 texthash.py "$c" | cut -d' ' -f1)" = "$want" ] && { cp "$c" "$got"; from=" (from the App Store tree)"; break; }
    done
  fi
  if [ ! -e "$got" ]; then
    echo "$file ($arch, $mod): variant $want not seen in $tries compiles (archive had $have), not in the App Store tree either; see dec-stable/variants-$file-$arch.log"
    missing=1; continue
  fi
  [ -e "$dst.archive" ] || cp -p "$dst" "$dst.archive"
  cp "$got" "$dst"
  echo "$file ($arch, $mod): archive had $have; Telegram's variant $want after $tries compiles$from, put in place"
  case " $mods " in *" $mod "*) ;; *) mods="$mods $mod";; esac
done < dec-stable/variants-todo.txt

[ -z "$mods" ] || ./prelink.sh $mods 2>&1 | grep -v "^ld: warning"
if [ "$missing" = 0 ] && [ -s dec-stable/variants-todo.txt ]; then   # only step 7's object may still differ
  left=$(python3 texthash.py --check "$ref" 2> /dev/null | grep -v '/arm64/ChatNeuralActivityView.o ' || true); [ -z "$left" ] || { echo "$left"; missing=1; }
fi
[ "$missing" = 0 ] && echo "VARIANTS-DONE: every object is the reference's, except the arm64 ChatNeuralActivityView.o of step 7" \
  || { echo "VARIANTS-INCOMPLETE: run again (compiled objects are kept)"; exit 1; }
