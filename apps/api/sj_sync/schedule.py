from dataclasses import dataclass
from datetime import datetime, timedelta

TICK_TOLERANCE_SECONDS = 90


@dataclass(frozen=True)
class Decision:
    action: str
    plan_at: datetime | None = None
    trigger: str | None = None


def _at(day, hour, minute) -> datetime:
    return datetime(day.year, day.month, day.day, hour, minute)


def _parse_hhmm(value: str) -> tuple[int, int]:
    hour, minute = value.split(":")
    return int(hour), int(minute)


def _in_window(moment: datetime, start: tuple[int, int], end: tuple[int, int]) -> bool:
    current = moment.hour * 60 + moment.minute
    start_min = start[0] * 60 + start[1]
    end_min = end[0] * 60 + end[1]
    if start_min == end_min:
        return False
    if start_min < end_min:
        return start_min <= current < end_min
    return current >= start_min or current < end_min


def next_fire_after(moment: datetime, mode: str, cfg: dict) -> datetime | None:
    if mode == "daily":
        candidate = moment.replace(hour=int(cfg["hour"]), minute=int(cfg["minute"]), second=0, microsecond=0)
        if candidate <= moment:
            candidate += timedelta(days=1)
        return candidate
    if mode == "weekly":
        days = set(int(day) for day in cfg["weekdays"])
        candidate = moment.replace(hour=int(cfg["hour"]), minute=int(cfg["minute"]), second=0, microsecond=0)
        if candidate <= moment:
            candidate += timedelta(days=1)
        for _ in range(8):
            if candidate.weekday() in days:
                return candidate
            candidate += timedelta(days=1)
        return None
    if mode == "interval":
        hours = int(cfg["hours"])
        start = _parse_hhmm(cfg["start"])
        end = _parse_hhmm(cfg["end"])
        found = []
        for shift in range(-1, 4):
            day = (moment + timedelta(days=shift)).date()
            base = _at(day, *start)
            for step in range(0, 24):
                point = base + timedelta(hours=hours * step)
                if point <= moment:
                    continue
                if point > moment + timedelta(days=3):
                    break
                if _in_window(point, start, end):
                    found.append(point)
        return min(found) if found else None
    return None


def latest_due(now: datetime, mode: str, cfg: dict, anchor: datetime) -> datetime | None:
    if mode in {None, "", "off"}:
        return None
    last = None
    # Daily and weekly schedules repeat within a week, so only the recent window matters.
    cursor = max(anchor, now - timedelta(days=8))
    for _ in range(400):
        nxt = next_fire_after(cursor, mode, cfg)
        if nxt is None or nxt > now:
            break
        if nxt > anchor:
            last = nxt
        cursor = nxt
    return last


def decide(now, mode, cfg, anchor, recorded, grace_minutes) -> Decision:
    due = latest_due(now, mode, cfg or {}, anchor)
    if due is None:
        return Decision("none")
    key = due.replace(microsecond=0).isoformat(timespec="seconds")
    if key in recorded:
        return Decision("none")
    age = (now - due).total_seconds()
    if age <= TICK_TOLERANCE_SECONDS:
        return Decision("run", due, "定时")
    if grace_minutes > 0 and age <= grace_minutes * 60:
        return Decision("run", due, "补执行")
    return Decision("miss", due, "定时")


def next_display(now, mode, cfg, anchor, recorded, grace_minutes):
    if mode in {None, "", "off"}:
        return None
    chosen = decide(now, mode, cfg, anchor, recorded, grace_minutes)
    if chosen.action == "run":
        return chosen.plan_at
    return next_fire_after(now, mode, cfg)
