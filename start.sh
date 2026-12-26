#!/bin/bash
set -eu
cd "$(dirname "$0")"
if ! command -v docker >/dev/null; then
  echo "找不到 Docker。若使用 Codespaces，请检查创建日志，并运行 Codespaces: Rebuild Container 后重试。" >&2
  exit 1
fi
umask 077
if [ ! -f .env ]; then
  echo "DB_PASSWORD=$(openssl rand -hex 24)" > .env
fi
docker compose up -d --wait db
python3 -m venv .venv
.venv/bin/python -m pip install -q -r requirements.txt
(cd frontend && npm ci --no-audit && npm run build)
if [ "${1:-}" = "--demo" ]; then
  export DEMO_PASSWORD="$(openssl rand -hex 10)"
fi
.venv/bin/python backend/db.py
unset DEMO_PASSWORD
exec .venv/bin/uvicorn main:app --app-dir backend --host 127.0.0.1 --port "${PORT:-8000}"
