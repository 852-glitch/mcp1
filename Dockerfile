FROM python:3.12-slim

WORKDIR /app

# Non-root user — never run as root in containers.
RUN useradd --create-home --shell /bin/bash mcp

# Install deps first (cache layer)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy app code with correct ownership
COPY --chown=mcp:mcp server.py http_server.py ./
COPY --chown=mcp:mcp data/ ./data/
COPY --chown=mcp:mcp lessons/ ./lessons/

USER mcp

# Fly.io will set PORT; default 8000 for local docker run
ENV PORT=8000
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:'+__import__('os').environ.get('PORT','8000')+'/health')"

CMD ["python", "http_server.py"]
