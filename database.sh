#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
umask 077
db(){ docker compose exec -T db "$@"; }
case "${1:-}" in
 backup)
  mkdir -p backups
  file=$(mktemp "backups/qinghe-$(date -u +%Y%m%dT%H%M%SZ)-XXXXXX.dump")
  trap 'rm -f "$file"' ERR
  db pg_dump -U postgres -Fc --no-owner --no-acl -n public --exclude-table-data=public.sessions --exclude-table-data=public.failures qinghe > "$file"
  db pg_restore --list < "$file" >/dev/null
  trap - ERR
  echo "$file"
  ;;
 restore)
  [[ -s "${2:-}" && "${3:-}" =~ ^qinghe_restore_[a-z0-9_]{1,40}$ ]] || { echo "需要备份文件和新的 qinghe_restore_ 开头的库名" >&2; exit 1; }
  db pg_restore --list < "$2" >/dev/null
  db createdb -U postgres "$3"
  db psql -U postgres -d "$3" -v ON_ERROR_STOP=1 -c "DROP SCHEMA public"
  db pg_restore -U postgres --single-transaction --no-owner --no-acl -d "$3" < "$2"
  db psql -U postgres -d "$3" -v ON_ERROR_STOP=1 -c "SELECT max(version) AS migration,(SELECT count(*) FROM members) AS members FROM migrations"
  ;;
 *) echo "bash database.sh backup | bash database.sh restore backups/文件.dump qinghe_restore_新库名" >&2; exit 1;;
esac
