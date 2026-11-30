FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.12.5 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PYTHONUNBUFFERED=1 PATH="/app/.venv/bin:$PATH" \
    SARTHI_DB_PATH=/data/sarthi.db SARTHI_AUDIO_DIR=/data/audio HOME=/home/sarthi
WORKDIR /app
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-dev --no-install-project
COPY app ./app
COPY scripts ./scripts
COPY testline ./testline
RUN useradd --create-home --uid 10001 sarthi && mkdir -p /data/audio && chown -R sarthi:sarthi /data /home/sarthi
COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN chmod +x /usr/local/bin/docker-entrypoint.sh
# Stays root here: the entrypoint chowns a freshly mounted volume (Railway, etc.) before
# dropping to the unprivileged `sarthi` user to run uvicorn. See docker-entrypoint.sh.
# No Dockerfile VOLUME instruction: Railway's builder rejects it, and docker-compose mounts
# its own named volume at /data regardless (see docker-compose.yml), so this changes nothing locally.
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=2).status==200 else 1)"
ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]
