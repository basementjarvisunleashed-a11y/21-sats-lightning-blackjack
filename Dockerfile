FROM python:3.12-slim
WORKDIR /app
COPY server.py sovereign.py rail16.py bitcoin17.py counting18.py spectator19.py operator20.py nostr.py qr.py index.html lobby.html gui.html play-offline.html /app/
ENV PORT=2121 DATA_DIR=/data CASHIER_CONFIG=/config/cashier.json STATIC_INDEX=/app/index.html STATIC_LOBBY=/app/lobby.html STATIC_GUI=/app/gui.html
EXPOSE 2121
HEALTHCHECK --interval=15s --timeout=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:2121/api/health', timeout=4)"
CMD ["python", "/app/server.py"]
