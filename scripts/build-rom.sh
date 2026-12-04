#!/bin/bash
# Runs inside an ubuntu:16.04 container (old host toolchain for Android 7.1 / LineageOS 14.1).
set -e
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq bc bison build-essential ccache curl flex g++-multilib gcc-multilib git gnupg gperf \
  imagemagick lib32ncurses5-dev lib32readline-dev lib32z1-dev liblz4-tool libncurses5-dev libsdl1.2-dev \
  libssl-dev libwxgtk3.0-dev libxml2 libxml2-utils lzop pngcrush rsync schedtool squashfs-tools xsltproc \
  zip unzip zlib1g-dev openjdk-8-jdk python python-mako xz-utils
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
export LC_ALL=C
export ALLOW_MISSING_DEPENDENCIES=true
export USE_CCACHE=1
export CCACHE_DIR=/root/.ccache
export ANDROID_JACK_VM_ARGS="-Dfile.encoding=UTF-8 -XX:+TieredCompilation -Xmx4g"

# Docker removes this container after each job. Preserve Jack's JVM startup
# output in build.log so it is included in the workflow's always-uploaded artifact.
dump_jack_server_log() {
  status=$?
  if [ "$status" -ne 0 ]; then
    echo "===== Jack server startup output (build exit $status) ====="
    if [ -f /root/.jack-server/logs/outputs.txt ]; then
      tail -n 200 /root/.jack-server/logs/outputs.txt
    else
      echo "Jack server startup output file was not created."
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
# Start Jack now so a broken local TLS handshake fails before a long compile.
./prebuilts/sdk/tools/jack-admin install-server \
  prebuilts/sdk/tools/jack-launcher.jar \
  prebuilts/sdk/tools/jack-server-4.8.ALPHA.jar
JACK_SERVER_VM_ARGUMENTS="$ANDROID_JACK_VM_ARGS" ./prebuilts/sdk/tools/jack-admin start-server
# Jack's TLS 1.0/1.1 handshake is needed by this older build; restore support in this disposable container.
JAVA_SECURITY="$JAVA_HOME/jre/lib/security/java.security"
if [ ! -f "$JAVA_SECURITY" ]; then
  JAVA_SECURITY=/etc/java-8-openjdk/security/java.security
fi
if [ ! -f "$JAVA_SECURITY" ]; then
  echo "Could not find the Java 8 security configuration." >&2
  exit 1
fi
sed -i '/^jdk\.tls\.disabledAlgorithms=/,/^[^[:space:]]/ {
  s/TLSv1, TLSv1\.1, //g
  s/, TLSv1, TLSv1\.1//g
  s/, TLSv1\.1//g
  s/, TLSv1//g
}' "$JAVA_SECURITY"
if sed -n '/^jdk\.tls\.disabledAlgorithms=/,/^[^[:space:]]/p' "$JAVA_SECURITY" | grep -Eq 'TLSv1(\.1)?'; then
  echo "TLSv1/TLSv1.1 remain disabled in Java security configuration." >&2
  exit 1
fi
# Generate the shared CyanogenMod platform resource sources before Java compilation.
mka org.cyanogenmod.platform-res -j"$(nproc)"
mka bacon -j"$(nproc)"
