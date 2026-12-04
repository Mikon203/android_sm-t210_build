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
git config --global user.name ci
git config --global user.email ci@users.noreply.github.com
ccache -M 20G
java -version
cd /lineage
set +e
source build/envsetup.sh
set -e
lunch lineage_lt02wifi-userdebug
# Generate the shared CyanogenMod platform resource sources before Java compilation.
mka org.cyanogenmod.platform-res -j"$(nproc)"
mka bacon -j"$(nproc)"
