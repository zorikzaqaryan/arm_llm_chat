# API, dispatcher, maintenance worker, migrations, operator CLI. No PyTorch, no Docling.
FROM ghcr.io/astral-sh/uv:0.13.0 AS uv

FROM python:3.12.16-slim-trixie AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1 \
    UV_PYTHON_DOWNLOADS=never UV_PROJECT_ENVIRONMENT=/opt/venv PATH=/opt/venv/bin:$PATH \
    HAYSTACK_TELEMETRY_ENABLED=False HF_HUB_DISABLE_TELEMETRY=1 DO_NOT_TRACK=1 HF_HOME=/models/hf
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-client-17 \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 app && useradd --uid 10001 --gid app --no-create-home --shell /usr/sbin/nologin app
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /app

FROM base AS build
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --extra api --no-install-project
COPY packages ./packages
COPY apps ./apps
COPY evaluation ./evaluation
RUN uv sync --frozen --no-dev --extra api --no-editable

FROM base AS runtime
COPY --from=build /opt/venv /opt/venv
COPY alembic.ini ./
COPY migrations ./migrations
COPY prompts ./prompts
COPY config ./config
RUN mkdir -p /data/blobs /data/staging /models /backups /app/config/generated \
    && chown -R app:app /data /models /backups /app/config/generated
ENV PROMPTS_DIR=/app/prompts
USER 10001:10001
EXPOSE 8000
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", \
     "--timeout-graceful-shutdown", "30", "--no-server-header", "--no-access-log"]
