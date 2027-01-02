FROM python:alpine

LABEL org.opencontainers.image.title="kerberos-web" \
      org.opencontainers.image.source="https://github.com/barrax63/kerberos" \
      org.opencontainers.image.licenses="AGPL-3.0-or-later" \
      org.opencontainers.image.description="Kerberos, web UI for the asterisk stack"

WORKDIR /app
COPY server.py anlage.py ansagen.py benutzer.py lists.py post.py probelauf.py sprache.py system.py en.json ./
COPY static ./static

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 10001:10001
EXPOSE 8000/tcp
CMD ["python3", "server.py"]
