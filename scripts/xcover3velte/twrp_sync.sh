#!/usr/bin/env bash
# Runs inside the helper container: sync the TWRP (omni) minimal manifest and drop in the device tree.
set -euo pipefail
T=/work/twrp
mkdir -p "$T"; cd "$T"
if [ ! -d .repo ]; then
  repo init -u https://github.com/minimal-manifest-twrp/platform_manifest_twrp_omni.git -b twrp-7.1 \
    --depth=1 --no-clone-bundle --no-repo-verify </dev/null
fi
for i in 1 2 3; do
  repo sync -c -j"$(nproc)" --no-clone-bundle --no-tags --optimized-fetch --prune --force-sync --retry-fetches=5 && break
  sleep 30
done
rm -rf device/samsung/xcover3velte
mkdir -p device/samsung
git clone -q --depth=1 -b android-6.0 https://github.com/TeamWin/android_device_samsung_xcover3velte device/samsung/xcover3velte
rm -rf device/samsung/xcover3velte/.git
echo "twrp sync ok"
