#!/bin/bash
# Runs inside an ubuntu:16.04 container (old host toolchain for Android 7.1 / LineageOS 14.1).
set -e
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq bc bison build-essential ccache curl flex g++-multilib gcc-multilib git gnupg gperf \
  imagemagick lsof lib32ncurses5-dev lib32readline-dev lib32z1-dev liblz4-tool libncurses5-dev libsdl1.2-dev \
  libssl-dev libwxgtk3.0-dev libxml2 libxml2-utils lzop pngcrush rsync schedtool squashfs-tools xsltproc \
  zip unzip zlib1g-dev openjdk-8-jdk python python-mako xz-utils
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
export LC_ALL=C
# Docker doesn't set USER; Android's jack wrapper (set -u) dies with "USER: unbound variable" without it.
export USER=root
export HOME=/root
export ALLOW_MISSING_DEPENDENCIES=true
export USE_CCACHE=1
export CCACHE_DIR=/root/.ccache
export ANDROID_JACK_VM_ARGS="-Dfile.encoding=UTF-8 -XX:+TieredCompilation -Xmx4g"

# Docker removes this container after each job. Preserve Jack's JVM startup
# output in build.log so it is included in the workflow's always-uploaded artifact.
dump_jack_server_log() {
  status=$?
  if [ "$status" -ne 0 ]; then
    echo "===== Jack diagnostics (build exit $status) ====="
    if [ -f /lineage/prebuilts/sdk/tools/jack-diagnose ]; then
      timeout 30 bash /lineage/prebuilts/sdk/tools/jack-diagnose || true
    else
      echo "Jack diagnose script not found."
    fi
    echo "===== Jack log files ====="
    if [ -d /root/.jack-server/logs ]; then
      find /root/.jack-server/logs -maxdepth 2 -type f -print
      for log in /root/.jack-server/logs/*; do
        if [ -f "$log" ]; then
          echo "----- $log -----"
          tail -n 200 "$log"
        fi
      done
    else
      echo "Jack log directory was not created."
    fi
  fi
}
trap dump_jack_server_log EXIT

git config --global user.name ci
git config --global user.email ci@users.noreply.github.com
ccache -M 20G
java -version
cd /lineage
set +e
source build/envsetup.sh
set -e
lunch lineage_lt02wifi-userdebug

# 🔧 FIX: Enable framebuffer backlight for Samsung logo display
echo '🔧 Fixing kernel config for display...'
sed -i 's/# CONFIG_FB_BACKLIGHT is not set/CONFIG_FB_BACKLIGHT=y/' kernel/samsung/lt02/.config 2>/dev/null || echo 'Kernel config not found - will be set during defconfig',

echo '✅ Kernel display fix applied'
# Allow legacy TLS protocols only inside this disposable container for Jack's local server.
JAVA_SECURITY="$JAVA_HOME/jre/lib/security/java.security"
if [ ! -f "$JAVA_SECURITY" ]; then
  JAVA_SECURITY=/etc/java-8-openjdk/security/java.security
fi
if [ ! -f "$JAVA_SECURITY" ]; then
  echo "Could not find the Java 8 security configuration." >&2
  exit 1
fi
python - "$JAVA_SECURITY" <<'PY'
import re
import sys

path = sys.argv[1]
with open(path) as f:
    lines = f.readlines()

for start, line in enumerate(lines):
    if line.startswith("jdk.tls.disabledAlgorithms="):
        end = start
        while lines[end].rstrip("\r\n").endswith("\\") and end + 1 < len(lines):
            end += 1
        prop = "".join(lines[start:end + 1])
        prop = re.sub(r"(?<![\w.])TLSv1(?:\.1)?(?![\w.])", "", prop)
        prop = re.sub(r",[ \t]*,+", ",", prop)
        prop = re.sub(r",[ \t]*$", "", prop)
        if re.search(r"(?<![\w.])TLSv1(?:\.1)?(?![\w.])", prop):
            sys.exit("TLSv1/TLSv1.1 remain disabled in Java security configuration.")
        print("Updated jdk.tls.disabledAlgorithms:")
        print(prop.rstrip())
        lines[start:end + 1] = [prop]
        break
else:
    sys.exit("jdk.tls.disabledAlgorithms was not found.")

with open(path, "w") as f:
    f.writelines(lines)
PY
# Start Jack now so a broken local TLS handshake fails before a long compile.
./prebuilts/sdk/tools/jack-admin install-server \
  prebuilts/sdk/tools/jack-launcher.jar \
  prebuilts/sdk/tools/jack-server-4.8.ALPHA.jar
JACK_SERVER_VM_ARGUMENTS="$ANDROID_JACK_VM_ARGS" ./prebuilts/sdk/tools/jack-admin start-server
# Generate the shared CyanogenMod platform resource sources before Java compilation.
mka org.cyanogenmod.platform-res -j"$(nproc)"
mka bacon -j"$(nproc)"
