#!/usr/bin/env bash
# Export MySQL dump for Docker/Windows transfer. Dump is NOT committed to git.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT_DIR="${ROOT}/docker/data"
STAMP="$(date +%Y%m%d_%H%M%S)"
OUT_FILE="${OUT_DIR}/linsy_audit_platform_${STAMP}.sql"

MYSQL_HOST="${MYSQL_HOST:-127.0.0.1}"
MYSQL_PORT="${MYSQL_PORT:-3306}"
MYSQL_USER="${MYSQL_USER:-root}"
MYSQL_DATABASE="${MYSQL_DATABASE:-linsy_audit_platform}"

mkdir -p "${OUT_DIR}"

if [ -z "${MYSQL_PASSWORD:-}" ]; then
  read -r -s -p "MySQL password for ${MYSQL_USER}@${MYSQL_HOST}: " MYSQL_PASSWORD
  echo
fi

echo "Exporting ${MYSQL_DATABASE} from ${MYSQL_HOST}:${MYSQL_PORT} ..."
if command -v mysqldump >/dev/null 2>&1; then
  MYSQLDUMP_BIN="$(command -v mysqldump)"
elif [ -x /usr/local/mysql/bin/mysqldump ]; then
  MYSQLDUMP_BIN=/usr/local/mysql/bin/mysqldump
else
  echo "mysqldump not found. Install MySQL client tools first." >&2
  exit 1
fi

"${MYSQLDUMP_BIN}" \
  -h"${MYSQL_HOST}" \
  -P"${MYSQL_PORT}" \
  -u"${MYSQL_USER}" \
  -p"${MYSQL_PASSWORD}" \
  --single-transaction \
  --routines \
  --triggers \
  --default-character-set=utf8mb4 \
  "${MYSQL_DATABASE}" > "${OUT_FILE}"

ln -sfn "$(basename "${OUT_FILE}")" "${OUT_DIR}/linsy_audit_platform_latest.sql"
echo "Wrote ${OUT_FILE}"
echo "Latest symlink: ${OUT_DIR}/linsy_audit_platform_latest.sql"
echo "Copy docker/data/*.sql to the Windows machine (do not commit to Git)."
