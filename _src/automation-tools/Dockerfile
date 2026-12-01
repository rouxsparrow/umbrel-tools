FROM python:3.12-alpine

# ffmpeg/ffprobe: đọc thời lượng clip và gộp đoạn tự cắt (không encode lại)
RUN apk add --no-cache ffmpeg tzdata

WORKDIR /app
COPY server.py clips.py youtube.py eventlog.py ./
COPY static ./static

ENV PYTHONUNBUFFERED=1 DATA_DIR=/data EXTERNAL_DIR=/external
EXPOSE 8080
ENTRYPOINT ["python", "/app/server.py"]
