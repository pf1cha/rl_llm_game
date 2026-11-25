#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"
if [ "${1:-docker}" = "local" ]; then
  [ -d .venv ] || python3 -m venv .venv
  .venv/bin/python -m pip install -r requirements.lock -e .
  exec .venv/bin/python -m uvicorn robot_intern.server:create_app \
    --factory --host 127.0.0.1 --port "${PORT:-8000}" --workers 1
else
  docker compose up --build -d
  echo "Office: http://localhost:8080"
fi
