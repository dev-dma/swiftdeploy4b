# ── STAGE: BASE IMAGE ──────────────────────────────────────────
# We start from Python 3.12 slim — "slim" means it's stripped down
# and lightweight (important! task says images must be under 300MB)
FROM python:3.12-slim

# ── LABELS ─────────────────────────────────────────────────────
# These are just sticky notes on our image — metadata
LABEL maintainer="swiftdeploy"
LABEL version="1.0.0"

# ── ENVIRONMENT VARIABLES ──────────────────────────────────────
# These are default values. Docker Compose will override them later.
# PYTHONDONTWRITEBYTECODE → don't create .pyc cache files (keeps image clean)
# PYTHONUNBUFFERED → print logs immediately (don't hold them in a buffer)
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MODE=stable \
    APP_VERSION=1.0.0 \
    APP_PORT=3000

# ── WORKING DIRECTORY ──────────────────────────────────────────
# This is like "cd /app" inside the container
# All future commands run from this folder
WORKDIR /app

# ── INSTALL DEPENDENCIES FIRST ─────────────────────────────────
# We copy requirements.txt BEFORE copying the rest of the code
# Why? Docker caches each step. If code changes but requirements don't,
# Docker skips reinstalling packages → much faster rebuilds! 🚀
COPY app/requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

# ── COPY APPLICATION CODE ──────────────────────────────────────
COPY app/ .

# ── CREATE A NON-ROOT USER ─────────────────────────────────────
# "appuser" is our limited chef — can run the app, nothing else
# groupadd → create a group called "appgroup"
# useradd  → create user "appuser" inside that group
RUN groupadd --system appgroup && \
    useradd --system --gid appgroup --no-create-home appuser

# Give this user ownership of the /app folder
RUN chown -R appuser:appgroup /app

# Switch FROM root TO appuser for all commands from here on
USER appuser

# ── EXPOSE PORT ────────────────────────────────────────────────
# Tell Docker "this container will listen on port 3000"
# This doesn't actually open the port — Docker Compose does that
EXPOSE 3000

# ── HEALTHCHECK ────────────────────────────────────────────────
# Docker will ping /healthz every 30 seconds to check if app is alive
# If it fails 3 times in a row → container marked as "unhealthy"
HEALTHCHECK --interval=30s --timeout=10s --start-period=15s --retries=3 \
    CMD python3 -c "import urllib.request; urllib.request.urlopen('http://localhost:3000/healthz')" \
    || exit 1

# ── START COMMAND ──────────────────────────────────────────────
# Gunicorn is our production server
# "main:app" means → in main.py, find the Flask object called "app"
# --workers 2 → run 2 worker processes to handle requests
# --bind → listen on all network interfaces on port 3000
CMD ["gunicorn", "main:app", \
     "--workers", "2", \
     "--bind", "0.0.0.0:3000", \
     "--access-logfile", "-", \
     "--error-logfile", "-"]
