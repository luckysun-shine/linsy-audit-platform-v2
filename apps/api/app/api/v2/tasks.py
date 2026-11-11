from flask import Blueprint, request
from flask_jwt_extended import jwt_required

from app.common.audit import write_operation
from app.common.errors import AppError
from app.common.response import success
from app.common.security import current_user
from app.extensions import db
from app.models import SysAsyncTask
from app.models.system import utcnow


tasks_bp = Blueprint("tasks", __name__)


@tasks_bp.post("")
@jwt_required()
def create_task():
    data = request.get_json(silent=True) or {}
    if not data.get("type"):
        raise AppError("VALIDATION_ERROR", "任务类型必填", 422)
    user = current_user()
    task = SysAsyncTask(task_type=data["type"], payload_json=data.get("payload"), creator_id=user.id)
    db.session.add(task)
    db.session.flush()
    write_operation(user.id, "create", "async_task", task.id, {"type": task.task_type})
    db.session.commit()
    return success(task.to_dict(), "任务已进入队列", 202)


@tasks_bp.get("")
@jwt_required()
def list_tasks():
    user = current_user()
    statement = db.select(SysAsyncTask).where(SysAsyncTask.creator_id == user.id).order_by(SysAsyncTask.created_at.desc())
    return success([task.to_dict() for task in db.session.scalars(statement.limit(100)).all()])


@tasks_bp.get("/<task_id>")
@jwt_required()
def task_detail(task_id: str):
    task = db.session.get(SysAsyncTask, task_id)
    if not task or task.creator_id != current_user().id:
        raise AppError("TASK_NOT_FOUND", "任务不存在", 404)
    return success(task.to_dict())


@tasks_bp.post("/<task_id>/cancel")
@jwt_required()
def cancel_task(task_id: str):
    user = current_user()
    task = db.session.get(SysAsyncTask, task_id)
    if not task or task.creator_id != user.id:
        raise AppError("TASK_NOT_FOUND", "任务不存在", 404)
    if task.status not in {"pending", "running"}:
        raise AppError("TASK_NOT_CANCELLABLE", "当前任务状态不可取消", 409)
    task.status = "cancelled"
    task.finished_at = utcnow()
    write_operation(user.id, "cancel", "async_task", task.id)
    db.session.commit()
    return success(task.to_dict(), "任务已取消")
