from datetime import timedelta

from app.extensions import db
from app.models import ModelProject, ModelRunRecord, SysUser
from app.models.system import utcnow
from app.services.model_schedule import apply_sync_run, compute_next_run, dispatch_due_model_projects


def _project(admin_id: str, **overrides) -> ModelProject:
    now = utcnow()
    defaults = {
        "code": "MDL-SCH-001",
        "name": "调度测试模型",
        "created_by": admin_id,
        "updated_by": admin_id,
        "run_cycle": "每日",
        "schedule_enabled": True,
        "next_run_at": now - timedelta(minutes=5),
        "status": "running",
    }
    defaults.update(overrides)
    item = ModelProject(**defaults)
    db.session.add(item)
    db.session.commit()
    return item


def test_compute_next_run_uses_cycle(app):
    with app.app_context():
        admin = db.session.scalar(db.select(SysUser).where(SysUser.username == "admin"))
        item = _project(admin.id, run_cycle="每周")
        nxt = compute_next_run(item, utcnow())
        assert nxt is not None
        assert (nxt - utcnow()).days >= 6


def test_dispatch_due_model_projects_creates_run_and_advances(app):
    with app.app_context():
        admin = db.session.scalar(db.select(SysUser).where(SysUser.username == "admin"))
        item = _project(admin.id, code="MDL-SCH-002", sync_pipeline_id=None)
        result = dispatch_due_model_projects()
        assert result["dueCount"] == 1
        assert result["launched"][0]["code"] == "MDL-SCH-002"
        db.session.refresh(item)
        assert item.next_run_at is not None and item.next_run_at > utcnow()
        runs = db.session.scalars(db.select(ModelRunRecord).where(ModelRunRecord.project_id == item.id)).all()
        assert len(runs) == 1
        assert runs[0].trigger_type == "自动调度"
        # second tick should not re-fire until next_run_at again
        again = dispatch_due_model_projects()
        assert again["dueCount"] == 0


def test_apply_sync_run_writes_terminal_status(app):
    with app.app_context():
        admin = db.session.scalar(db.select(SysUser).where(SysUser.username == "admin"))
        item = _project(admin.id, code="MDL-SCH-003", schedule_enabled=False, next_run_at=None)
        row = ModelRunRecord(
            project=item,
            run_code="RUN-SYNC-001",
            started_at=utcnow(),
            trigger_type="手动执行",
            status="running",
            operator_name="tester",
            sync_run_id=99,
        )
        db.session.add(row)
        db.session.commit()
        apply_sync_run(item, row, {
            "id": 99,
            "status": "成功",
            "biz_date": "2026-05-01",
            "trigger_mode": "手动",
            "duration": "1分20秒",
            "steps": [{"status": "成功", "name_snapshot": "抽取"}],
        })
        assert row.status == "success"
        assert row.finished_at is not None
        assert row.duration_seconds == 80
        assert item.health_note == "运行正常"
