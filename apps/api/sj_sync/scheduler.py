import logging
import threading
from datetime import datetime

from sj_sync.engine import default_biz_date
from sj_sync.schedule import decide, next_display


class Scheduler:
    def __init__(self, store, engine):
        self.store = store
        self.engine = engine
        self._stop = threading.Event()
        self._thread = None

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="sj-sync-scheduler", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()

    def _loop(self):
        while not self._stop.wait(20):
            try:
                self.tick()
            except Exception:
                logging.exception("调度检查失败")

    def tick(self, now=None):
        moment = (now or datetime.now()).replace(microsecond=0)
        grace = self.store.settings()["grace_minutes"]
        biz_date = default_biz_date(moment.date()).isoformat()
        for pipeline in self.store.scheduled_pipelines():
            anchor = datetime.fromisoformat(pipeline["schedule_anchor"])
            choice = decide(
                moment,
                pipeline["schedule_mode"],
                pipeline["schedule"],
                anchor,
                self.store.recorded_plans(pipeline["id"]),
                grace,
            )
            if choice.action == "none":
                continue
            full = self.store.get_pipeline(pipeline["id"])
            plan_time = choice.plan_at.replace(microsecond=0).isoformat(timespec="seconds")
            if choice.action == "miss":
                self.engine.record_miss(full, biz_date, plan_time)
            else:
                self.engine.launch_pipeline(full, biz_date, trigger=choice.trigger, plan_time=plan_time)

    def upcoming(self, pipeline):
        if not pipeline["enabled"] or pipeline["schedule_mode"] == "off":
            return None
        anchor = datetime.fromisoformat(pipeline["schedule_anchor"])
        moment = datetime.now().replace(microsecond=0)
        return next_display(
            moment,
            pipeline["schedule_mode"],
            pipeline["schedule"],
            anchor,
            self.store.recorded_plans(pipeline["id"]),
            self.store.settings()["grace_minutes"],
        )
