FROM ubuntu:16.04
ENV DEBIAN_FRONTEND=noninteractive LANG=C.UTF-8 LC_ALL=C \
    JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
RUN apt-get update && apt-get install -y --no-install-recommends \
      bc bison build-essential ccache cpio curl file flex g++-multilib gcc-multilib \
      git gnupg gperf imagemagick kmod lib32ncurses5-dev lib32readline-dev lib32z1-dev \
      libc6-dev-i386 libelf-dev libgl1-mesa-dev liblz4-tool libncurses5-dev libsdl1.2-dev \
      libssl-dev libtool libx11-dev libxml2 libxml2-utils lzop m4 make openssl p7zip-full \
      patch pkg-config pngcrush python python-dev rsync schedtool squashfs-tools \
      unzip wget x11proto-core-dev xsltproc vim-common xz-utils zip zlib1g-dev \
      openjdk-8-jdk ca-certificates \
    && rm -rf /var/lib/apt/lists/*
# Jack server (Android 7.1) needs legacy TLS enabled on modern OpenJDK 8
RUN sed -i -E '/^jdk\.tls\.disabledAlgorithms=/ s/TLSv1(\.1)?, ?//g' \
      /usr/lib/jvm/java-8-openjdk-amd64/jre/lib/security/java.security || true
RUN git config --system user.name "xcover3velte-ci" \
    && git config --system user.email "ci@xcover3velte.invalid" \
    && git config --system color.ui false
