#!/usr/bin/env bash
# Runs inside the helper container. Produces /work/firmware/AP_*.tar.md5 (stock SM-G389F AP package).
set -euo pipefail
FW=/work/firmware
MODEL="${MODEL:-SM-G389F}"
CSC="${CSC:-XEO}"
mkdir -p "$FW"

if ls "$FW"/AP_*.tar.md5 >/dev/null 2>&1; then
  echo "Reusing cached $(ls "$FW"/AP_*.tar.md5 | head -n1)"
  exit 0
fi

# 1) Optional direct firmware zip (e.g. a samfw link). Failure here is not fatal.
if [ -n "${FIRMWARE_URL:-}" ]; then
  echo "Trying firmware_url ..."
  if curl -fL --retry 3 -A "Mozilla/5.0 (X11; Linux x86_64)" -e "https://samfw.com/" \
        "$FIRMWARE_URL" -o "$FW/fw_url.zip" && unzip -tq "$FW/fw_url.zip" >/dev/null 2>&1; then
    unzip -o -j "$FW/fw_url.zip" 'AP_*' -d "$FW" && rm -f "$FW/fw_url.zip"
    ls "$FW"/AP_*.tar.md5 >/dev/null 2>&1 && exit 0
  fi
  echo "::warning::firmware_url did not give a valid zip (expired token?); falling back to Samsung FUS"
  rm -f "$FW/fw_url.zip"
fi

# 2) Samsung FUS via samloader-rs (no IMEI needed). Resumable, AP package only.
for reg in "$CSC" XEO DBT BTU ITV PHN XEF XEU TMZ ROM; do
  echo "== samloader $MODEL / $reg =="
  if samloader download -m "$MODEL" -r "$reg" -s ap -d "$FW" ${FIRMWARE_VERSION:+-v "$FIRMWARE_VERSION"}; then
    if ls "$FW"/AP_*.tar.md5 >/dev/null 2>&1; then
      ls -la "$FW"
      exit 0
    fi
  fi
done

echo "::error::Could not obtain SM-G389F firmware (FUS failed for all regions and no valid firmware_url)."
exit 1
