# syntax=docker/dockerfile:1.7
#
# Shortlist API.
#   docker build -t shortlist-api .                      # TF-IDF engine, ~350 MB
#   docker build -t shortlist-api:minilm --build-arg ENGINE=minilm .
#                                                         # all-MiniLM-L6-v2 baked in, ~1.5 GB
# The runtime image needs no network: NLTK corpora (and the model, for minilm)
# are downloaded at build time.

ARG PYTHON_VERSION=3.12

# ── builder: resolve dependencies into a self-contained virtualenv ──────────
FROM python:${PYTHON_VERSION}-slim AS builder
ARG ENGINE=tfidf
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PATH=/opt/venv/bin:$PATH
RUN python -m venv /opt/venv
WORKDIR /build
COPY requirements.txt requirements-lite.txt ./

# minilm: install CPU-only PyTorch first so sentence-transformers doesn't pull
# ~2 GB of CUDA wheels. (On arm64, PyPI's torch wheels are already CPU-only.)
RUN set -eux; \
    if [ "$ENGINE" = "minilm" ]; then \
      if [ "$(uname -m)" = "x86_64" ]; then TORCH_INDEX="--index-url https://download.pytorch.org/whl/cpu"; fi; \
      pip install ${TORCH_INDEX:-} torch==2.5.1; \
      pip install -r requirements.txt; \
    else \
      pip install -r requirements-lite.txt; \
    fi

RUN python -m nltk.downloader -q -d /opt/nltk_data stopwords wordnet omw-1.4

ENV HF_HOME=/opt/hf
RUN mkdir -p /opt/hf && if [ "$ENGINE" = "minilm" ]; then \
      python -c "from sentence_transformers import SentenceTransformer as S; S('sentence-transformers/all-MiniLM-L6-v2')"; \
    fi

# ── runtime: slim image, non-root user, offline ────────────────────────────
FROM python:${PYTHON_VERSION}-slim AS runtime
ARG ENGINE=tfidf
ENV PATH=/opt/venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    NLTK_DATA=/opt/nltk_data \
    NLTK_AUTO_DOWNLOAD=0 \
    HF_HOME=/opt/hf \
    HF_HUB_OFFLINE=1 \
    SEMANTIC_BACKEND=${ENGINE} \
    LOG_FORMAT=json

RUN useradd --create-home --uid 10001 shortlist
COPY --from=builder /opt/venv /opt/venv
COPY --from=builder /opt/nltk_data /opt/nltk_data
COPY --from=builder --chown=shortlist /opt/hf /opt/hf
WORKDIR /app
COPY app ./app
USER shortlist

EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=2).status == 200 else 1)"

# One worker: the model and metrics are per-process, and the batch limiter
# caps concurrency inside it. Scale out with more containers, not workers.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips=*"]
