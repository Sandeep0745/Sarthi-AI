#!/bin/sh
# Railway (and other volume-backed hosts) mount a fresh volume at /data owned by root,
# overriding the ownership baked into the image at build time. Fix it up as root, then
# drop to the unprivileged `sarthi` user before running the app. No-op under docker-compose,
# where /data is already owned correctly by the image build step.
set -e
mkdir -p "${SARTHI_AUDIO_DIR:-/data/audio}"
chown -R sarthi:sarthi /data 2>/dev/null || true
exec su -s /bin/sh sarthi -c "uvicorn app.main:create_app --factory --host 0.0.0.0 --port ${PORT:-8000}"
