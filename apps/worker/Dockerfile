FROM python:3.14.7-slim AS dependencies
COPY --from=ghcr.io/astral-sh/uv:0.13.12 /uv /usr/local/bin/uv
WORKDIR /app
ENV PATH="/app/.venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-managed-python --no-cache
COPY src/ ./src/
COPY apps/worker/__init__.py ./apps/worker/
USER 10001:10001
