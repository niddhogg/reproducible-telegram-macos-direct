#!/bin/bash
# Step 7: ChatNeuralCloud.step(to:size:) for arm64, from two compiler runs (see 13.3.0/notes/step.md).
#
# The Swift optimizer gives step() and stepMotes() in several variants; Telegram's binary has a combination that never
# came out of one compile on our Mac. 13.3.0/step-ir/ holds the two IR files, each a plain output of the Swift frontend
# (-emit-irgen) for this file; LLVM gave the same object from the same IR in 6 of 6 runs. This script:
#   1. writes the archive's compile job for the file, split in two stages (make-step-jobs.py);
#   2. unpacks the two IR files and checks their SHA-256 against step-ir/SHA256SUMS.txt;
#   3. puts stepMotes' body from the second file into the first, with its debug info (irmix.py mixdbg);
#   4. generates the object with the archive job's flags (stage-codegen.sh) and checks its texthash against
#      object-hashes.txt;
#   5. puts it into the archive's intermediates (the archive's own object kept as *.archive) and redoes the prelink.
#
# usage: ./step-from-ir.sh /path/to/repo/13.3.0
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); cd "$here"
R=${1:?usage: step-from-ir.sh PATH/TO/REPO/13.3.0}; R=$(cd "$R" && pwd)
AI=/Users/mikerenoir/Library/Caches/TelegramCI/Stable/DerivedData/Build/Intermediates.noindex/ArchiveIntermediates/Release/IntermediateBuildFilesPath
REL=NeuralActivityUI.build/Release/NeuralActivityUI.build/Objects-normal/arm64/ChatNeuralActivityView.o
STEPMOTES='$s16NeuralActivityUI04ChatA5CloudV9stepMotes33_51D2AABF418F605D6C3BAF342D9432CALL_4time4sizeySf_SdSo6CGSizeVtF'
export REPRO_ARCHIVE_LOG=$here/logs-stable/xcodebuild.log.archive REPRO_EPOCH=1796051901
[ -s "$REPRO_ARCHIVE_LOG" ] || { echo "no logs-stable/xcodebuild.log.archive: run step 4 first"; exit 1; }

python3 make-step-jobs.py
M=$here/dec-stable/stepmix; mkdir -p "$M"
gunzip -c "$R/step-ir/step-4799ddd1.ll.gz" > "$M/step-4799ddd1.ll"
gunzip -c "$R/step-ir/stepMotes-ea38af35.ll.gz" > "$M/stepMotes-ea38af35.ll"
(cd "$M" && grep -E ' (step-4799ddd1|stepMotes-ea38af35)\.ll$' "$R/step-ir/SHA256SUMS.txt" | shasum -a 256 -c -)

python3 irmix.py mixdbg "$M/step-4799ddd1.ll" "$M/mixed.ll" "$STEPMOTES=$M/stepMotes-ea38af35.ll"
(cd /Users/mikerenoir/build-Stable/telegrammacos && HOME=/Users/mikerenoir DEVELOPER_DIR=/Applications/Xcode_26.2.app/Contents/Developer \
  SOURCE_DATE_EPOCH=1796051901 bash "$here/dec-stable/stage-codegen.sh" "$M/mixed.ll" "$M/ChatNeuralActivityView.o")

want=$(grep "  $REL\$" "$R/object-hashes.txt" | cut -c1-12)
have=$(python3 texthash.py "$M/ChatNeuralActivityView.o" | cut -c1-12)
[ "$have" = "$want" ] || { echo "the generated object has texthash $have, the reference $want"; exit 1; }
dst=$AI/$REL
[ -e "$dst.archive" ] || cp -p "$dst" "$dst.archive"
cp "$M/ChatNeuralActivityView.o" "$dst"
./prelink.sh NeuralActivityUI 2>&1 | grep -v "^ld: warning"
echo "STEP-DONE: ChatNeuralActivityView.o (arm64) from the two IR files, texthash $have as in the reference"
