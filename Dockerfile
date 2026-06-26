FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_SYSTEM_PYTHON=1

RUN apt-get update && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

# Copy manifests first — dep layer stays cached unless pyproject.toml/uv.lock changes
# README.md is required because pyproject.toml declares `readme = "README.md"`;
# hatchling reads it while building package metadata for the editable install.
COPY pyproject.toml uv.lock README.md ./
COPY src ./src
# Editable install so docker compose watch / volume mounts reflect code changes immediately
RUN uv pip install --no-cache -e .

CMD ["uvicorn", "meeting_ai.main:app", "--host", "0.0.0.0", "--port", "8000"]

HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD curl --fail http://localhost:8000/health || exit 1
