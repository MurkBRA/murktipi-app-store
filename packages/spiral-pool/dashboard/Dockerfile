# syntax=docker/dockerfile:1

FROM python:3.14-slim-trixie

ARG SPIRAL_POOL_VERSION=3.1.0

LABEL org.opencontainers.image.title="Spiral Pool Dashboard" \
      org.opencontainers.image.description="Multi-arch slim Spiral Pool web dashboard" \
      org.opencontainers.image.source="https://github.com/SpiralPool/Spiral-Pool" \
      org.opencontainers.image.version="${SPIRAL_POOL_VERSION}"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DASHBOARD_AUTH_ENABLED=true \
    DASHBOARD_SESSION_LIFETIME=24

RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/* \
    && useradd -r -m -s /bin/bash spiraluser

COPY --from=upstream src/dashboard/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt \
    && rm -f /tmp/requirements.txt

RUN mkdir -p /home/spiraluser/.spiralpool /app/data /spiralpool/data /spiralpool/dashboard/data \
    && chown -R spiraluser:spiraluser /home/spiraluser /app/data /spiralpool/data /spiralpool/dashboard/data \
    && chmod 700 /app/data /spiralpool/dashboard/data \
    && chmod 775 /spiralpool/data

COPY --from=upstream --chown=spiraluser:spiraluser src/dashboard /app
COPY --from=upstream --chown=spiraluser:spiraluser src/sentinel/miner_automation.py /app/miner_automation.py

WORKDIR /app
USER spiraluser

EXPOSE 1618

HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
    CMD curl -fsS http://127.0.0.1:1618/api/health/live || exit 1

CMD ["python", "dashboard.py"]
