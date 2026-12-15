# Estágio 1: interface
FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

# Estágio 2: API e worker
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 WEB_DIST=/app/web/dist UPLOAD_DIR=/app/data/uploads \
    DEMO_GABARITO=/app/examples/gabarito.json
WORKDIR /app
RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-por \
    && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1000 lastro
COPY pyproject.toml ./
COPY src/ src/
RUN pip install --no-cache-dir .
COPY alembic.ini ./
COPY migrations/ migrations/
COPY --from=web /web/dist web/dist
COPY examples/ examples/
RUN mkdir -p /app/data/uploads && chown -R lastro /app/data
USER lastro
EXPOSE 8000
CMD ["uvicorn", "lastro.api.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
