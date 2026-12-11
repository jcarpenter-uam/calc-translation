# Stage 1: Build the Vite frontend
FROM node:24-slim AS builder

WORKDIR /app

COPY package.json package-lock.json ./
COPY clients/web/package.json clients/web/
COPY clients/desktop/package.json clients/desktop/
COPY clients/ui/package.json clients/ui/

RUN npm ci --workspace=clients/web --workspace=clients/ui \
    && test ! -e node_modules/electron

COPY clients/web/ clients/web/
COPY clients/ui/ clients/ui/

RUN npm run build:web

# Stage 2: Run the python app
FROM python:3.13-slim

LABEL org.opencontainers.image.source="https://github.com/jcarpenter-uam/calc-translation"

ENV PYTHONUNBUFFERED=1 \
  PYTHONDONTWRITEBYTECODE=1 \
  PIP_NO_CACHE_DIR=off \
  PIP_DISABLE_PIP_VERSION_CHECK=on \
  PIP_DEFAULT_TIMEOUT=100 \
  DATA_DIR=/server/data

WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY server/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

RUN addgroup --system calc-translator && adduser --system --ingroup calc-translator --shell /bin/sh calc-translator

COPY --from=builder /app/clients/web/dist ./web/dist

# Copy only the runtime source into the final image.
COPY server/main.py ./
COPY server/calc_translation ./calc_translation/
RUN mkdir -p /server/data \
    && chown -R calc-translator:calc-translator /app /server/data

USER calc-translator

EXPOSE 8000

CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--ws", "websockets-sansio", "--timeout-graceful-shutdown", "15"]
