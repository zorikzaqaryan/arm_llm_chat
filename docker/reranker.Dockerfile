# Optional reranker (disabled by default; enable only after evaluation shows benefit).
FROM ghcr.io/astral-sh/uv:0.13.0 AS uv

FROM python:3.12.16-slim-trixie AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1 \
    UV_PYTHON_DOWNLOADS=never UV_PROJECT_ENVIRONMENT=/opt/venv PATH=/opt/venv/bin:$PATH \
    HF_HUB_DISABLE_TELEMETRY=1 DO_NOT_TRACK=1 HF_HOME=/models/hf HF_HUB_OFFLINE=1
RUN groupadd --gid 10001 app && useradd --uid 10001 --gid app --no-create-home --shell /usr/sbin/nologin app
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /app

FROM base AS build
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --extra reranker --no-install-project
COPY packages ./packages
COPY apps ./apps
COPY evaluation ./evaluation
RUN uv sync --frozen --no-dev --extra reranker --no-editable

FROM base AS runtime
COPY --from=build /opt/venv /opt/venv
USER 10001:10001
EXPOSE 8002
CMD ["uvicorn", "reranker.main:app", "--host", "0.0.0.0", "--port", "8002", "--workers", "1", "--no-server-header"]
