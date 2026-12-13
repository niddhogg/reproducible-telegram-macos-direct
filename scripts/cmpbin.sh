#!/bin/bash
# Compare final/bin/NAME with the store's copy at REL (path inside Telegram.app/Contents), per arch, before the signature.
here=$(cd "$(dirname "$0")" && pwd); name=$1; rel=$2
ST=${REPRO_STORE:-${STORE_APP:-$here/x/ru.keepcoder.Telegram.pkg/Payload/Telegram.app}}/Contents/$rel; S=$(mktemp -d); trap 'rm -rf "$S"' EXIT
for a in x86_64 arm64; do lipo -thin $a "$here/${REPRO_FINAL:-final}/bin/$name" -output $S/o-$a; lipo -thin $a "$ST" -output $S/s-$a
  echo "$name $a: $(python3 "$here/thindiff.py" $S/s-$a $S/o-$a | head -4 | tr '\n' ' ')"; done
