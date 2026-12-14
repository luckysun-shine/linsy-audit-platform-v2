"""Call the embedded data-sync workspace from model project flows."""

from __future__ import annotations

import requests

from app.common.errors import AppError

_UPSTREAM = "http://127.0.0.1:8766"


def _request(method: str, path: str, **kwargs):
    try:
        response = requests.request(method, f"{_UPSTREAM}{path}", timeout=kwargs.pop("timeout", 30), **kwargs)
    except requests.RequestException as exc:
        raise AppError("SYNC_UNAVAILABLE", "数据同步服务暂时不可用，请确认平台已启动同步模块", 503) from exc
    if response.status_code >= 400:
        detail = ""
        try:
            payload = response.json()
            detail = str(payload.get("detail") or payload.get("message") or "")
        except ValueError:
            detail = (response.text or "")[:200]
        raise AppError("SYNC_ERROR", detail or "数据同步请求失败", response.status_code if response.status_code < 500 else 502)
    if response.status_code == 204 or not response.content:
        return None
    return response.json()


def list_pipelines() -> list[dict]:
    data = _request("GET", "/api/pipelines") or {}
    return list(data.get("pipelines") or [])


def get_pipeline(pipeline_id: int) -> dict:
    data = _request("GET", f"/api/pipelines/{pipeline_id}")
    if not data:
        raise AppError("NOT_FOUND", "关联的数据同步流水线不存在", 404)
    return data


def run_pipeline(pipeline_id: int, biz_date: str) -> int:
    data = _request("POST", f"/api/pipelines/{pipeline_id}/run", json={"biz_date": biz_date}) or {}
    run_id = data.get("id")
    if not run_id:
        raise AppError("SYNC_ERROR", "流水线已触发但未返回运行编号", 502)
    return int(run_id)


def get_run(run_id: int) -> dict:
    data = _request("GET", f"/api/runs/{run_id}")
    if not data:
        raise AppError("NOT_FOUND", "数据同步运行记录不存在", 404)
    return data
