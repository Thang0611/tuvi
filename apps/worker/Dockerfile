FROM python:3.14.7-slim@sha256:51dafde81dbdb6ebde285137a295cf18a47ca95234fe388a343719cb97305b3d AS dependencies
COPY --from=ghcr.io/astral-sh/uv:0.13.12@sha256:9a080616fc96583cc7014041433121eec66b0e00d255a25b4d9ba81397716fbb /uv /usr/local/bin/uv
WORKDIR /app
ENV PATH="/app/.venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --group report --compile-bytecode --no-managed-python --no-cache
COPY src/ ./src/
COPY apps/worker/__init__.py ./apps/worker/
RUN groupadd --gid 10001 tuvi && useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin tuvi
USER 10001:10001

FROM dependencies AS runtime
COPY apps/worker/*.py apps/worker/*.typ ./apps/worker/
COPY contracts/events/*.json ./contracts/events/
CMD ["python", "-m", "apps.worker.celery_app"]
