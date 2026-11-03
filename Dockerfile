# Build the Vite dashboard separately, then ship only the built frontend and
# Python runtime in the final image.
FROM node:22-alpine AS frontend-builder

WORKDIR /src
COPY frontend/package.json frontend/package-lock.json ./frontend/
RUN npm ci --prefix frontend
COPY frontend ./frontend
RUN npm run build --prefix frontend

FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    PORT=8797 \
    ALLOWED_HOSTS=* \
    ALLOWED_ORIGINS=* \
    TRADEBRAHMA_UPSTREAM_BASE=https://tradebrahma.in \
    TERMINAL_DB_PATH=/data/terminal.sqlite3 \
    RESEARCH_CACHE_PATH=/data/research_cache.json

WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY backend ./backend
COPY --from=frontend-builder /src/frontend/dist ./frontend/dist
RUN mkdir -p /data

EXPOSE 8797
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.getenv('PORT', '8797') + '/healthz', timeout=3)"

CMD ["sh", "-c", "uvicorn backend.main:app --host ${HOST:-0.0.0.0} --port ${PORT:-8797} --proxy-headers"]
