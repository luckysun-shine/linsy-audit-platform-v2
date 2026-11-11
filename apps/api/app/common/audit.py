from flask import g, request

from app.extensions import db
from app.models import BizOperationLog


def write_operation(actor_id: str | None, action: str, resource_type: str,
                    resource_id: str | None = None, detail: dict | None = None) -> None:
    db.session.add(BizOperationLog(
        actor_id=actor_id, action=action, resource_type=resource_type,
        resource_id=resource_id, detail_json=detail,
        trace_id=getattr(g, "trace_id", None), ip_address=request.remote_addr,
    ))
