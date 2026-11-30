# syntax=docker/dockerfile:1
FROM debian:trixie-slim AS build
RUN apt-get update && apt-get upgrade -y && apt-get install -y --no-install-recommends g++ cmake ninja-build ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /src
COPY . .
RUN cmake -S secure-web/worker -B /build -G Ninja -DCMAKE_BUILD_TYPE=Release && cmake --build /build --target swa_web_indicators --parallel 2 && printf '[1,2,3,4,5]\n' | /build/swa_web_indicators >/dev/null
FROM python:3.12-slim-trixie AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/*
RUN groupadd -g 10001 swa && useradd --no-log-init -u 10001 -g 10001 -M swa && mkdir -p /data /app && chown 10001:10001 /data
WORKDIR /app
FROM base AS worker
RUN apt-get update && apt-get install -y --no-install-recommends libstdc++6 && rm -rf /var/lib/apt/lists/*
COPY --from=build /build/swa_web_indicators /usr/local/bin/swa_web_indicators
COPY secure-web/worker/server.py /app/server.py
USER 10001:10001
HEALTHCHECK --interval=15s --timeout=3s --retries=5 CMD ["python","-I","-c","import urllib.request; urllib.request.urlopen('http://127.0.0.1:8090/health', timeout=2).close()"]
CMD ["python","-I","/app/server.py"]
FROM base AS api
COPY secure-web/api /app/api
COPY secure-web/web /app/web
USER 10001:10001
HEALTHCHECK --interval=15s --timeout=3s --retries=5 CMD ["python","-I","-c","import urllib.request; urllib.request.urlopen('http://127.0.0.1:8088/api/health', timeout=2).close()"]
CMD ["python","-I","/app/api/server.py"]
