#!/bin/sh
set -eu

echo "==> waiting for MySQL..."
python - <<'PY'
import os
import sys
import time

from sqlalchemy import create_engine, text

url = os.environ.get("DATABASE_URL", "")
if not url:
    print("DATABASE_URL is required", file=sys.stderr)
    sys.exit(1)

deadline = time.time() + int(os.environ.get("DB_WAIT_SECONDS", "90"))
last_error = None
while time.time() < deadline:
    try:
        engine = create_engine(url, pool_pre_ping=True)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        print("MySQL is ready")
        sys.exit(0)
    except Exception as exc:  # noqa: BLE001 - bootstrap wait loop
        last_error = exc
        time.sleep(2)

print(f"MySQL not ready: {last_error}", file=sys.stderr)
sys.exit(1)
PY

if [ "${RUN_DB_UPGRADE:-true}" = "true" ]; then
  echo "==> flask db upgrade"
  flask --app manage db upgrade
fi

if [ "${RUN_INIT_V2_SYSTEM:-true}" = "true" ]; then
  echo "==> flask init-v2-system"
  if [ -n "${V2_BOOTSTRAP_ADMIN_USERNAME:-}" ] && [ -n "${V2_BOOTSTRAP_ADMIN_PASSWORD:-}" ]; then
    flask --app manage init-v2-system \
      --admin-username "${V2_BOOTSTRAP_ADMIN_USERNAME}" \
      --admin-name "${V2_BOOTSTRAP_ADMIN_NAME:-系统管理员}" \
      --admin-password "${V2_BOOTSTRAP_ADMIN_PASSWORD}"
  else
    flask --app manage init-v2-system
  fi
fi

echo "==> starting API"
exec "$@"
