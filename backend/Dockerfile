# Hugging Face Spaces (Docker) — backend image for the Smart Roster API.
# HF injects DATABASE_URL / JWT_SECRET / CORS_ORIGINS as container env vars
# (set in the Space's Settings -> Variables -> Secrets).
FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

# HF Spaces expects the app on port 7860 (PORT env overrides if provided).
EXPOSE 7860
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
