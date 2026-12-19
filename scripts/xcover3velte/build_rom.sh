#!/usr/bin/env bash
# Runs inside the Ubuntu 16.04 container. Compiles the ROM (brunch xcover3velte).
set -eo pipefail
export WORK=/work LOS=/work/lineage
VARIANT="${BUILD_VARIANT:-userdebug}"
export LC_ALL=C
export USE_CCACHE=1 CCACHE_DIR="$WORK/ccache" CCACHE_EXEC=/usr/bin/ccache
export WITH_DEXPREOPT=false TARGET_USES_MKE2FS=true ALLOW_MISSING_DEPENDENCIES=true
export ANDROID_JACK_VM_ARGS="-Dfile.encoding=UTF-8 -XX:+TieredCompilation -Xmx4g"
export CM_BUILDTYPE=UNOFFICIAL
ccache -M 60G >/dev/null || true
mkdir -p "$WORK/out/artifacts"

cd "$LOS"
./prebuilts/sdk/tools/jack-admin kill-server >/dev/null 2>&1 || true
set +u
source build/envsetup.sh
brunch xcover3velte "$VARIANT" 2>&1 | tee "$WORK/out/lineage-build.log"
./prebuilts/sdk/tools/jack-admin kill-server >/dev/null 2>&1 || true

OUTP="$LOS/out/target/product/xcover3velte"
ls -la "$OUTP" | head -40
cp -v "$OUTP"/lineage-*.zip "$OUTP"/cm-*.zip "$WORK/out/artifacts/" 2>/dev/null || true
[ -f "$OUTP/recovery.img" ] && cp -v "$OUTP/recovery.img" "$WORK/out/artifacts/lineage-recovery-xcover3velte.img"
[ -f "$OUTP/boot.img" ] && cp -v "$OUTP/boot.img" "$WORK/out/artifacts/boot-xcover3velte.img"
ls "$WORK"/out/artifacts/*.zip >/dev/null
