# Ingestion worker (Docling + Tesseract hye) and model-init. Also the test-runner image.
FROM ghcr.io/astral-sh/uv:0.13.0 AS uv

FROM python:3.12.16-slim-trixie AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1 \
    UV_PYTHON_DOWNLOADS=never UV_PROJECT_ENVIRONMENT=/opt/venv PATH=/opt/venv/bin:$PATH \
    HAYSTACK_TELEMETRY_ENABLED=False HF_HUB_DISABLE_TELEMETRY=1 DO_NOT_TRACK=1 HF_HOME=/models/hf \
    DOCLING_ARTIFACTS_PATH=/models/docling OMP_NUM_THREADS=4
RUN apt-get update && apt-get install -y --no-install-recommends \
        tesseract-ocr tesseract-ocr-hye tesseract-ocr-eng tesseract-ocr-rus \
        libglib2.0-0 libgl1 postgresql-client-17 fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/* \
    && tesseract --list-langs | grep -qx hye \
    && groupadd --gid 10001 app && useradd --uid 10001 --gid app --no-create-home --shell /usr/sbin/nologin app
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /app

FROM base AS build
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --extra worker --no-install-project
COPY packages ./packages
COPY apps ./apps
COPY evaluation ./evaluation
RUN uv sync --frozen --no-dev --extra worker --no-editable

FROM base AS runtime
COPY --from=build /opt/venv /opt/venv
COPY prompts ./prompts
COPY config ./config
RUN mkdir -p /data/blobs /data/staging /models /app/config/generated /home/app \
    && chown -R app:app /data /models /app/config/generated /home/app
ENV PROMPTS_DIR=/app/prompts HOME=/home/app
USER 10001:10001
CMD ["celery", "-A", "worker.celery_app", "worker", "-Q", "ingest", "-c", "1", "--without-gossip", \
     "--without-mingle", "-Ofair", "--loglevel", "INFO"]

# ---------------------------------------------------------------------------- tests (compose.test.yaml)
FROM base AS test
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --extra worker --extra ui --group dev --no-install-project
COPY packages ./packages
COPY apps ./apps
COPY evaluation ./evaluation
COPY migrations ./migrations
COPY alembic.ini ./
COPY prompts ./prompts
COPY config ./config
COPY tests ./tests
RUN uv sync --frozen --extra worker --extra ui --group dev --no-editable \
    && mkdir -p /data/blobs /data/staging /home/app && chown -R app:app /data /home/app
ENV PROMPTS_DIR=/app/prompts HOME=/home/app
USER 10001:10001
CMD ["pytest", "-q"]
