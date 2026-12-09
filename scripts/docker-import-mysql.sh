#!/usr/bin/env bash
# Import a SQL dump into the host MySQL used by Docker Compose (not a MySQL container).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DUMP="${1:-${ROOT}/docker/data/linsy_audit_platform_latest.sql}"
COMPOSE_ENV_FILE="${COMPOSE_ENV_FILE:-${ROOT}/.env.docker}"

if [ ! -f "${DUMP}" ]; then
  echo "Dump not found: ${DUMP}" >&2
  echo "Usage: $0 [path/to/dump.sql]" >&2
  exit 1
fi

if [ -f "${COMPOSE_ENV_FILE}" ]; then
  # shellcheck disable=SC1090
  set -a
  # shellcheck source=/dev/null
  . "${COMPOSE_ENV_FILE}"
  set +a
fi

# Import runs on the host, so prefer 127.0.0.1 over host.docker.internal.
MYSQL_HOST="${MYSQL_HOST:-127.0.0.1}"
if [ "${MYSQL_HOST}" = "host.docker.internal" ]; then
  MYSQL_HOST="127.0.0.1"
fi
MYSQL_PORT="${MYSQL_PORT:-3306}"
MYSQL_USER="${MYSQL_USER:-root}"
MYSQL_DATABASE="${MYSQL_DATABASE:-linsy_audit_platform}"

if [ -z "${MYSQL_PASSWORD:-}" ]; then
  read -r -s -p "MySQL password for ${MYSQL_USER}@${MYSQL_HOST}: " MYSQL_PASSWORD
  echo
fi

if command -v mysql >/dev/null 2>&1; then
  MYSQL_BIN="$(command -v mysql)"
elif [ -x /usr/local/mysql/bin/mysql ]; then
  MYSQL_BIN=/usr/local/mysql/bin/mysql
else
  echo "mysql client not found. Install MySQL client tools first." >&2
  exit 1
fi

echo "Creating database if needed: ${MYSQL_DATABASE}"
"${MYSQL_BIN}" -h"${MYSQL_HOST}" -P"${MYSQL_PORT}" -u"${MYSQL_USER}" -p"${MYSQL_PASSWORD}" \
  -e "CREATE DATABASE IF NOT EXISTS \`${MYSQL_DATABASE}\` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"

echo "Importing ${DUMP} into ${MYSQL_HOST}:${MYSQL_PORT}/${MYSQL_DATABASE} ..."
"${MYSQL_BIN}" -h"${MYSQL_HOST}" -P"${MYSQL_PORT}" -u"${MYSQL_USER}" -p"${MYSQL_PASSWORD}" \
  "${MYSQL_DATABASE}" < "${DUMP}"

echo "Import finished. Restart API if it is already running:"
echo "  docker compose --env-file ${COMPOSE_ENV_FILE} up -d api web"
