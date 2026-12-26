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
log=$(mktemp)
trap 'rm -f "$log"' EXIT
set -o pipefail
if ! docker compose up -d --wait db 2>&1 | tee "$log"; then
  # Codespaces 恢复后，旧容器的可写层可能不可用。只处理这一种错误。
  grep -Eq 'RWLayer of container [0-9a-f]+ is unexpectedly nil' "$log" || exit 1
  id=$(docker compose ps -aq db)
  volume=$(docker inspect --format '{{range .Mounts}}{{if eq .Destination "/var/lib/postgresql/data"}}{{.Name}}{{end}}{{end}}' "$id")
  expected=$(docker compose config --format json | python3 -c 'import json,sys; print(json.load(sys.stdin)["volumes"]["data"]["name"])')
  if [ "$volume" != "$expected" ] || ! docker volume inspect "$volume" >/dev/null ||
     ! docker run --rm --network none --mount "type=volume,src=$volume,dst=/check,readonly" \
       --entrypoint sh postgres:16-alpine -c 'test "$(cat /check/PG_VERSION)" = 16 && test -s /check/global/pg_control'; then
    echo "无法确认原数据库卷，已停止恢复。请保留 .env 和数据卷。" >&2
    exit 1
  fi
  echo "已核对数据卷 $volume，正在重建数据库容器并重试一次。"
  docker rm "$id"
  docker compose up -d --wait db
fi
rm -f "$log"
trap - EXIT
python3 -m venv .venv
.venv/bin/python -m pip install -q -r requirements.txt
(cd frontend && npm ci --no-audit && npm run build)
if [ "${1:-}" = "--demo" ]; then
  export DEMO_PASSWORD="$(openssl rand -hex 10)"
fi
.venv/bin/python backend/db.py
unset DEMO_PASSWORD
exec .venv/bin/uvicorn main:app --app-dir backend --host 127.0.0.1 --port "${PORT:-8000}"
