#!/bin/bash
# Re-run the archive's prelink (ld -r) of MODULE for both archs and its universal object, from the log commands.
# usage: prelink.sh MODULE...
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
export DEVELOPER_DIR=/Applications/Xcode_26.2.app/Contents/Developer SOURCE_DATE_EPOCH=${REPRO_EPOCH:-1796143396}
for mod in "$@"; do
  for arch in x86_64 arm64; do c=$(python3 "$here/logcmd.py" "Ld " "/$mod.build/Objects-normal/$arch/Binary/$mod.o normal $arch"); (eval "$c"); done
  c=$(python3 "$here/logcmd.py" "CreateUniversalBinary " "UninstalledProducts/macosx/$mod.o "); (eval "$c")
  echo "prelinked $mod"
done
