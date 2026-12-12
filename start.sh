#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"
mode=${1:-docker}

case "$mode" in
  local)
    if [ ! -x .venv/bin/python ]; then
      python3 -m venv .venv
      .venv/bin/python -m pip install --upgrade pip
      .venv/bin/python -m pip install -r requirements.lock -e '.[rl]'
    fi
    echo "Office: http://127.0.0.1:${PORT:-8000}  |  Ctrl+C stops the server."
    exec .venv/bin/python -m uvicorn robot_intern.web.server:create_app \
      --factory --host 127.0.0.1 --port "${PORT:-8000}" --workers 1
    ;;
  docker)
    docker compose up --build -d
    echo "Office: http://localhost:8080"
    ;;
  *)
    echo "Usage: $0 [docker|local]" >&2
    exit 2
    ;;
esac
