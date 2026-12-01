FROM python:3.12-alpine

# ssh + ssh-keygen cho nút Tắt; user uid 1000 vì ssh cần user có thật trong /etc/passwd
RUN apk add --no-cache openssh-client openssh-keygen tzdata \
 && adduser -D -u 1000 -h /home/app app

WORKDIR /app
COPY server.py eventlog.py ./
COPY static ./static

USER 1000:1000
ENV PYTHONUNBUFFERED=1 DATA_DIR=/data
EXPOSE 8080
ENTRYPOINT ["python", "/app/server.py"]
CMD ["web"]
