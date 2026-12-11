# Build stage: uv installs only the main dependencies from uv.lock.
FROM python:3.13-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:0.12.7 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=0
WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

COPY src ./src
RUN uv sync --locked --no-dev --no-editable

# Final image: only the virtual environment, without uv.
FROM python:3.13-slim
RUN useradd --create-home app
COPY --from=builder --chown=app:app /app/.venv /app/.venv
WORKDIR /app
USER app
ENV PATH="/app/.venv/bin:$PATH" \
    FASTMCP_TRANSPORT=http \
    FASTMCP_HOST=0.0.0.0 \
    FASTMCP_PORT=8080
EXPOSE 8080
CMD ["odoo-mcp"]
