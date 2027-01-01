# Stage 1: Build webclaw-mcp with browser (Chromium/CDP) feature
FROM rust:1.93-bookworm AS builder

ARG WEBCLAW_REF=main

RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    ca-certificates \
    pkg-config \
    libssl-dev \
    cmake \
    clang \
    python3 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /build
RUN git clone --depth 1 --branch "${WEBCLAW_REF}" https://github.com/0xMassi/webclaw.git .
COPY patch-stats.py /tmp/patch-stats.py
COPY patch-searxng.py /tmp/patch-searxng.py
RUN python3 /tmp/patch-stats.py && python3 /tmp/patch-searxng.py && rm /tmp/patch-stats.py /tmp/patch-searxng.py
RUN cargo build --release -p webclaw-mcp --features browser

# Stage 2: Minimal runtime with Chromium
FROM debian:bookworm-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    chromium \
    fonts-liberation \
    fonts-noto-color-emoji \
    && rm -rf /var/lib/apt/lists/*

COPY --from=builder /build/target/release/webclaw-mcp /usr/local/bin/webclaw-mcp

# Containers run without user-namespace sandbox support by default.
RUN printf '#!/bin/sh\nexec /usr/bin/chromium --no-sandbox --disable-dev-shm-usage "$@"\n' > /usr/local/bin/chromium-wrapper \
    && chmod 0755 /usr/local/bin/chromium-wrapper
ENV WEBCLAW_CHROME=/usr/local/bin/chromium-wrapper

RUN useradd --system --create-home --uid 10001 webclaw
USER webclaw

EXPOSE 8000

ENTRYPOINT ["webclaw-mcp"]
CMD ["--http", "0.0.0.0:8000"]
