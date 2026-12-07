# Streamlit UI. No database, model, or file-volume credentials.
FROM ghcr.io/astral-sh/uv:0.13.0 AS uv

FROM python:3.12.16-slim-trixie AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1 \
    UV_PYTHON_DOWNLOADS=never UV_PROJECT_ENVIRONMENT=/opt/venv PATH=/opt/venv/bin:$PATH \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false DO_NOT_TRACK=1
RUN groupadd --gid 10001 app && useradd --uid 10001 --gid app --create-home --shell /usr/sbin/nologin app
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /app

FROM base AS build
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --extra ui --no-install-project
COPY packages ./packages
COPY apps ./apps
COPY evaluation ./evaluation
RUN uv sync --frozen --no-dev --extra ui --no-editable

FROM base AS runtime
COPY --from=build /opt/venv /opt/venv
COPY apps/ui/app.py /app/ui/app.py
COPY apps/ui/.streamlit /app/ui/.streamlit
WORKDIR /app/ui
USER 10001:10001
EXPOSE 8501
CMD ["streamlit", "run", "/app/ui/app.py"]
