FROM golang:1.25-trixie AS builder
RUN test "$(go env GOARCH)" = amd64 && \
    go install github.com/spraot/gphotos-cdp@c317540df771ee72c01c72d1f714ba742696b435 && \
    go version -m /go/bin/gphotos-cdp > /modules.txt && \
    cp /go/pkg/mod/github.com/spraot/gphotos-cdp@*/LICENSE /cdp-license

FROM debian:trixie-slim
RUN test "$(dpkg --print-architecture)" = amd64 && apt-get update && \
    DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    ca-certificates chromium chromium-sandbox fonts-liberation libimage-exiftool-perl python3 tzdata && \
    rm -rf /var/lib/apt/lists/*
COPY --from=builder /go/bin/gphotos-cdp /usr/local/bin/
COPY --from=builder /modules.txt /cdp-license /usr/share/doc/gphotos-cdp/
COPY --chmod=755 app.py /app/app.py
ENV HOME=/tmp TZ=UTC PYTHONDONTWRITEBYTECODE=1
USER 10001:10001
ENTRYPOINT ["/app/app.py"]
CMD ["sync"]
