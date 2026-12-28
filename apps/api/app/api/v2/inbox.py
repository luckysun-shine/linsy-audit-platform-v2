from flask import Blueprint, request
from flask_jwt_extended import jwt_required

from app.common.errors import AppError
from app.common.response import success
from app.common.security import current_user
from app.services.inbox import InboxService

inbox_bp = Blueprint("inbox", __name__)


@inbox_bp.get("")
@jwt_required()
def list_inbox():
    return success(InboxService(current_user()).list_items())


@inbox_bp.post("/read")
@jwt_required()
def mark_inbox_read():
    data = request.get_json(silent=True) or {}
    item_key = str(data.get("itemKey") or data.get("key") or "").strip()
    if not item_key:
        raise AppError("VALIDATION_ERROR", "itemKey 必填", 422)
    return success(InboxService(current_user()).mark_read(item_key), "已标记已读")
