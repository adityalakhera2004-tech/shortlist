# syntax=docker/dockerfile:1.7
#
# Single-container build for the public demo: FastAPI serves both the API and the
# built UI, with the TF-IDF engine. Local development and docker compose use
# backend/Dockerfile and frontend/Dockerfile instead.
#
#   docker build -t shortlist . && docker run --rm -p 10000:10000 shortlist

FROM node:20-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend ./
RUN VITE_DEMO_NOTICE=1 npm run build

FROM python:3.12-slim AS builder
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python -m venv /opt/venv
COPY backend/requirements-lite.txt /tmp/
RUN /opt/venv/bin/pip install -r /tmp/requirements-lite.txt \
 && /opt/venv/bin/python -m nltk.downloader -q -d /opt/nltk_data stopwords wordnet omw-1.4

FROM python:3.12-slim
ENV PATH=/opt/venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    NLTK_DATA=/opt/nltk_data \
    NLTK_AUTO_DOWNLOAD=0 \
    SEMANTIC_BACKEND=tfidf \
    STATIC_DIR=/app/static \
    MAX_FILES=20 \
    MAX_CONCURRENT_BATCHES=1 \
    LOG_FORMAT=json \
    PORT=10000
RUN useradd --create-home --uid 10001 shortlist
COPY --from=builder /opt/venv /opt/venv
COPY --from=builder /opt/nltk_data /opt/nltk_data
WORKDIR /app
COPY backend/app ./app
COPY --from=web /web/dist ./static
USER shortlist
EXPOSE 10000
# Hosts such as Render set PORT; 10000 is Render's default.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*'"]
