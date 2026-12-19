#!/usr/bin/env bash
# Runs inside the Ubuntu 16.04 container: build TWRP recovery.img from the omni minimal manifest.
set -eo pipefail
export LC_ALL=C
cd /work/twrp
mkdir -p /work/out/artifacts
set +u
source build/envsetup.sh
lunch omni_xcover3velte-eng
mka recoveryimage 2>&1 | tee /work/out/twrp-build.log
cp -v out/target/product/xcover3velte/recovery.img /work/out/artifacts/twrp-recovery-xcover3velte.img
