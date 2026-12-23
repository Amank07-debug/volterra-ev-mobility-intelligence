# VOLTERRA API + pipeline image (also used by the one-shot `seed` job)
FROM python:3.11-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app/src/backend:/app/src/ml ML_MODEL_DIR=/app/models
# libgomp1: OpenMP runtime needed by LightGBM
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 curl && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY scripts/ scripts/
COPY src/backend/ src/backend/
COPY src/ml/ src/ml/
COPY docs/DATA_DICTIONARY.md docs/
RUN useradd --create-home --uid 1000 volterra && mkdir -p /app/models /app/data && chown -R volterra /app
USER volterra
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 CMD curl -fsS http://localhost:8000/v1/health || exit 1
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers ${API_WORKERS:-2} --app-dir src/backend"]
