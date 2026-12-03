# ---------- 1) Frontend ----------
FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# ---------- 2) Backend ----------
FROM python:3.13-slim AS app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HOME=/tmp \
    HF_HOME=/data/models/hf \
    HORACULO_DATA_DIR=/data \
    HORACULO_STATIC_DIR=/app/static

RUN groupadd -g 10001 horaculo && useradd -u 10001 -g horaculo -M -s /usr/sbin/nologin horaculo
WORKDIR /app
COPY backend/requirements.txt ./
RUN pip install -r requirements.txt
COPY backend/app ./app
COPY --from=web /web/dist ./static
RUN mkdir -p /data && chown horaculo:horaculo /data

# Versión visible en el panel (la pasa scripts/servidor.sh; va al final para no invalidar la caché)
ARG HORACULO_COMMIT=""
ARG HORACULO_BUILT_AT=""
ENV HORACULO_COMMIT=${HORACULO_COMMIT} HORACULO_BUILT_AT=${HORACULO_BUILT_AT}

USER 10001:10001
# 8000: la app · 8001: el panel de control
EXPOSE 8000 8001
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4).status==200 else 1)"
CMD ["python", "-m", "app.serve"]
