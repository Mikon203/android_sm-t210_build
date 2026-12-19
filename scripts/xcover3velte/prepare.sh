#!/usr/bin/env bash
# Runs inside the helper container (python 3.11 + modern repo). Does everything except compiling.
set -euo pipefail
export WORK=/work LOS=/work/lineage STOCK=/work/stock
S=/scripts
mkdir -p "$LOS" "$STOCK" "$WORK/ref"

# ---- 2a. shallow sync
cd "$LOS"
if [ ! -d .repo ]; then
  repo init -u https://github.com/LineageOS/android.git -b cm-14.1 --depth=1 --no-clone-bundle --no-repo-verify </dev/null
fi
mkdir -p .repo/local_manifests
cat > .repo/local_manifests/xcover3velte.xml <<'XML'
<?xml version="1.0" encoding="UTF-8"?>
<manifest>
  <remove-project name="LineageOS/android_hardware_samsung" />
  <project name="LineageOS/android_hardware_samsung" path="hardware/samsung" remote="github" revision="cm-14.1" clone-depth="1" />
  <project name="TeamWin/android_kernel_samsung_xcover3velte" path="kernel/samsung/xcover3velte" remote="github" revision="android-6.0" clone-depth="1" />
</manifest>
XML
# undo our own edits from a previous run so repo sync can update cleanly
for d in frameworks/base vendor/cm build kernel/samsung/xcover3velte; do
  if [ -e "$d/.git" ]; then git -C "$d" checkout -f -- . 2>/dev/null || true; fi
done
for i in 1 2 3; do
  repo sync -c -j"$(nproc)" --no-clone-bundle --no-tags --optimized-fetch --prune --force-sync --retry-fetches=5 && break
  echo "repo sync attempt $i failed; retrying"; sleep 30
done
test -d hardware/samsung && test -d kernel/samsung/xcover3velte

# ---- 2b. microG signature spoofing + apps
cd "$LOS/frameworks/base"
if ! grep -q FAKE_PACKAGE_SIGNATURE core/res/AndroidManifest.xml; then
  curl -fsSL --retry 3 \
    https://raw.githubusercontent.com/lineageos4microg/docker-lineage-cicd/master/src/signature_spoofing_patches/android_frameworks_base-N.patch \
    -o /tmp/spoof.patch
  git apply --whitespace=nowarn /tmp/spoof.patch || patch -p1 < /tmp/spoof.patch
fi
grep -q FAKE_PACKAGE_SIGNATURE core/res/AndroidManifest.xml
cd "$LOS"
rm -rf vendor/microg
python3 "$S/microg_fetch.py" "$LOS/vendor/microg"

# ---- 3. kernel tuning
rm -rf "$WORK/ref/twrp_device"
git clone -q --depth=1 -b android-6.0 https://github.com/TeamWin/android_device_samsung_xcover3velte "$WORK/ref/twrp_device"
python3 "$S/tune_kernel.py"

# ---- 5a. unpack stock firmware
AP=$(ls "$WORK"/firmware/AP_*.tar.md5 | head -n1)
RAW="$STOCK/raw"; rm -rf "$RAW" "$STOCK/system" "$STOCK/boot.img"; mkdir -p "$RAW" "$STOCK/system"
members=$(tar -tf "$AP" | grep -E '^(system|boot)\.img' || true)
[ -n "$members" ] || { echo "no system.img/boot.img inside $AP"; tar -tf "$AP" | head; exit 1; }
# shellcheck disable=SC2086
tar -xf "$AP" -C "$RAW" $members
for f in "$RAW"/*.lz4; do [ -e "$f" ] && lz4 -d -f "$f" "${f%.lz4}" && rm -f "$f"; done
SYS=$(ls "$RAW"/system.img* | head -n1)
BOOT=$(ls "$RAW"/boot.img* | head -n1)
cp -f "$BOOT" "$STOCK/boot.img"
if file -b "$SYS" | grep -qi sparse; then simg2img "$SYS" "$RAW/system.raw"; else mv "$SYS" "$RAW/system.raw"; fi
rm -f "$SYS"
# debugfs extracts ext4 content (incl. symlinks) without loop devices
debugfs -R "rdump / $STOCK/system" "$RAW/system.raw" >/dev/null 2>&1 || true
rm -f "$RAW/system.raw"
test -f "$STOCK/system/build.prop" || { echo "system.img extraction failed"; ls "$STOCK/system" | head; exit 1; }
grep -E '^ro\.(build\.(fingerprint|version\.release)|product\.model)' "$STOCK/system/build.prop" || true

# ---- 4/5b. device tree + blobs
python3 "$S/synth_tree.py"
"$LOS/device/samsung/xcover3velte/extract-files.sh" "$STOCK/system"

# ---- 6. debloat
cd "$LOS"
PKGS="Eleven Apollo Email Exchange2 LiveWallpapers LiveWallpapersPicker VisualizationWallpapers PhotoTable PhotoPhase Galaxy4 HoloSpiralWallpaper MagicSmokeWallpapers NoiseField PhaseBeam CMUpdater Updater Terminal Screencast LockClock"
FILES=$(ls vendor/cm/config/*.mk build/target/product/*.mk)
for pkg in $PKGS; do
  for f in $FILES; do
    sed -i -E "s/(^|[[:space:]])${pkg}([[:space:]]|\\\\|$)/\1\2/g" "$f"
  done
done
for f in $FILES; do
  sed -i 's#frameworks/base/data/sounds/AllAudio.mk#frameworks/base/data/sounds/AudioPackage2.mk#g' "$f"
done
echo "prepare.sh finished OK"
