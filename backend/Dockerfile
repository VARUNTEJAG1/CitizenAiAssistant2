# One image for everything. Build context is the repository root:  docker build -f backend/Dockerfile .
FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ .
RUN npm run build

FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-tel libpq5 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ .
COPY --from=web /web/dist ./static
COPY sample_docs /sample_docs
ENV PYTHONUNBUFFERED=1 UPLOAD_DIR=/tmp/uploads CHROMA_DIR=/tmp/chroma
EXPOSE 8000
# Applies migrations, seeds the sample services and the admin account (safe to repeat), then starts the API
# and the web app together.
CMD ["sh", "-c", "alembic upgrade head && python -m app.seed && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
