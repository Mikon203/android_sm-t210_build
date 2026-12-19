#!/bin/bash
# Usage: ./extract-files.sh [path-to-stock-/system-dir]   (no argument = pull from a running device via adb)
set -e
VENDOR=samsung
DEVICE=xcover3velte
MY_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$MY_DIR/../../.." && pwd)"
SRC="$1"
OUT="$ROOT/vendor/$VENDOR/$DEVICE"
PROP="$OUT/proprietary"

rm -rf "$OUT"
mkdir -p "$PROP"
echo "# Auto-generated vendor makefile" > "$OUT/$DEVICE-vendor.mk"
echo "# Auto-generated" > "$OUT/BoardConfigVendor.mk"

count=0
while IFS= read -r FILE; do
  case "$FILE" in ""|\#*) continue;; esac
  mkdir -p "$PROP/$(dirname "$FILE")"
  if [ -n "$SRC" ]; then
    cp -a "$SRC/$FILE" "$PROP/$FILE"
  else
    adb pull "/system/$FILE" "$PROP/$FILE" >/dev/null
  fi
  echo "PRODUCT_COPY_FILES += vendor/$VENDOR/$DEVICE/proprietary/$FILE:system/$FILE" >> "$OUT/$DEVICE-vendor.mk"
  count=$((count + 1))
done < "$MY_DIR/proprietary-files.txt"
echo "Extracted $count files into $OUT"
