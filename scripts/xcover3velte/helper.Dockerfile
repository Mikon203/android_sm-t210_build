FROM python:3.11-slim-bookworm
ENV DEBIAN_FRONTEND=noninteractive PYTHONUNBUFFERED=1 LC_ALL=C.UTF-8
RUN apt-get update && apt-get install -y --no-install-recommends \
      git curl ca-certificates unzip xz-utils lz4 cpio e2fsprogs android-sdk-libsparse-utils \
      rsync patch file bc procps \
    && rm -rf /var/lib/apt/lists/*
# Google repo launcher (needs python >= 3.6, which is why sync runs here and not on Ubuntu 16.04)
RUN curl -fsSL https://storage.googleapis.com/git-repo-downloads/repo -o /usr/local/bin/repo \
    && chmod +x /usr/local/bin/repo
# samloader-rs: the only Samsung FUS client that still works (Samsung rotated the old protocol keys,
# so python samloader is dead). No IMEI needed; can fetch just the AP package.
RUN curl -fsSL -o /tmp/sl.zip \
      https://github.com/topjohnwu/samloader-rs/releases/download/3.0.0/samloader-v3.0.0-linux-x86_64.zip \
    && unzip -q /tmp/sl.zip -d /usr/local/bin && chmod +x /usr/local/bin/samloader && rm /tmp/sl.zip
RUN git config --system user.name "xcover3velte-ci" \
    && git config --system user.email "ci@xcover3velte.invalid" \
    && git config --system color.ui false \
    && git config --system safe.directory '*'
