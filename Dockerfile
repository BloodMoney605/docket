# syntax=docker/dockerfile:1
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DOCKET_CONTAINER=1 \
    DOCKET_HOST=0.0.0.0 \
    DOCKET_PORT=8765 \
    DOCKET_OPEN_BROWSER=0 \
    DOCKET_DATA_DIR=/data \
    DOCKET_LOG_LEVEL=INFO

WORKDIR /srv/docket

COPY pyproject.toml README.md LICENSE ./
COPY app ./app

RUN python -m pip install --upgrade pip \
    && python -m pip install . \
    && addgroup --system docket \
    && adduser --system --ingroup docket --home /data docket \
    && mkdir -p /data \
    && chown -R docket:docket /data

USER docket
VOLUME ["/data"]
EXPOSE 8765

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8765/api/health', timeout=4)" || exit 1

CMD ["docket"]
