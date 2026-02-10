FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=off \
    PIP_DISABLE_PIP_VERSION_CHECK=on \
    PIP_DEFAULT_TIMEOUT=100 \
    UV_SYSTEM_PYTHON=1

WORKDIR /app

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

# Install dependencies first for caching
COPY pyproject.toml .
RUN uv pip install -r pyproject.toml --system

# Copy application
COPY src src
COPY migrations migrations
COPY alembic.ini .

# Env variable setup (can be overridden)
ENV PYTHONPATH=/app/src

# Default command (overridden in docker-compose)
CMD ["uv", "run", "app"]
