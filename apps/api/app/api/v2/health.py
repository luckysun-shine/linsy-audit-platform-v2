from datetime import UTC, datetime

from flask import Blueprint, current_app
from sqlalchemy import text

from app.common.response import success
from app.extensions import db


health_bp = Blueprint("health", __name__)


@health_bp.get("/live")
def live():
    return success(
        {
            "service": "linsy-audit-platform-v2-api",
            "version": "0.1.0",
            "environment": current_app.config["ENV_NAME"],
            "status": "UP",
            "timestamp": datetime.now(UTC).isoformat(),
        }
    )


@health_bp.get("/ready")
def ready():
    db.session.execute(text("SELECT 1"))
    return success(
        {
            "service": "linsy-audit-platform-v2-api",
            "status": "READY",
            "checks": {"database": "UP"},
            "timestamp": datetime.now(UTC).isoformat(),
        }
    )

