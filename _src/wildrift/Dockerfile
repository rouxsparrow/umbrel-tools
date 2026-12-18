# Wild Rift Companion: FastAPI + SQLite backend serving the built Vue app.
# The image holds code only. Crawled data, videos and the hand-made/translated seed live in /data
# (Umbrel app data), the app crawls everything itself on first start.

FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends tzdata && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./backend/
COPY VERSION ./VERSION
COPY --from=web /web/dist ./frontend/dist

ENV PYTHONUNBUFFERED=1 WR_DATA_DIR=/data WR_SEED_DIR=/data/seed WR_TZ=Asia/Singapore
WORKDIR /app/backend
EXPOSE 8790
CMD ["uvicorn", "wr.app:app", "--host", "0.0.0.0", "--port", "8790", "--no-access-log", "--proxy-headers", "--forwarded-allow-ips", "*"]
