from __future__ import annotations

import json
import os
import re
import unicodedata
from copy import deepcopy
from functools import lru_cache
from pathlib import Path


CATALOG_PATH = Path(__file__).resolve().parents[1] / "data" / "policy_catalog.json"


@lru_cache(maxsize=1)
def load_policy_catalog() -> dict:
    if not CATALOG_PATH.is_file():
        return {"source": {"total": 0}, "items": []}
    payload = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or not isinstance(payload.get("items"), list):
        raise ValueError("制度目录数据格式不正确")
    return payload


def _normalize_title(value: str) -> str:
    text = unicodedata.normalize("NFKC", str(value or ""))
    text = text.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
    return re.sub(r"\s+", "", text)


def policy_file_root() -> Path | None:
    candidates: list[Path] = []
    env_root = str(os.environ.get("POLICY_FILE_ROOT") or "").strip()
    if env_root:
        candidates.append(Path(env_root))
    here = Path(__file__).resolve()
    candidates.append(Path("/app/policy_files"))
    candidates.append(here.parents[1] / "data" / "policy_files")
    for parent in here.parents:
        candidates.append(parent / "docs" / "active_institutions_pdf")
    for path in candidates:
        if path.is_dir():
            return path
    return None


@lru_cache(maxsize=1)
def policy_file_index() -> dict[str, Path]:
    root = policy_file_root()
    if not root:
        return {}
    index: dict[str, Path] = {}
    for path in root.glob("*.pdf"):
        index[_normalize_title(path.stem)] = path
    return index


def policy_file_path(row: dict) -> Path | None:
    path = policy_file_index().get(_normalize_title(str(row.get("title") or "")))
    if not path or not path.is_file():
        return None
    root = policy_file_root()
    if not root:
        return None
    resolved = path.resolve()
    if root.resolve() not in resolved.parents and resolved.parent != root.resolve():
        return None
    return resolved


def attach_policy_file(row: dict) -> dict:
    path = policy_file_path(row)
    row["hasFile"] = bool(path)
    row["fileName"] = path.name if path else ""
    row["fileSize"] = path.stat().st_size if path else 0
    row["attachmentCount"] = 1 if path else 0
    return row


def policy_documents() -> list[dict]:
    return [attach_policy_file(row) for row in deepcopy(load_policy_catalog()["items"])]


def policy_source() -> dict:
    source = deepcopy(load_policy_catalog().get("source") or {})
    files = sum(1 for row in load_policy_catalog()["items"] if policy_file_path(row))
    source["fileCount"] = files
    return source


def policy_haystack(row: dict) -> str:
    fields = [
        row.get("title"), row.get("code"), row.get("category"), row.get("owner"),
        row.get("creator"), row.get("secretLevel"), row.get("docType"),
        row.get("version"), " ".join(row.get("tags") or []),
    ]
    return " ".join(str(item or "") for item in fields).lower()


def policy_facets(rows: list[dict]) -> dict:
    def counts(key: str) -> list[dict]:
        tally: dict[str, int] = {}
        for row in rows:
            value = str(row.get(key) or "").strip()
            if value:
                tally[value] = tally.get(value, 0) + 1
        return [{"value": name, "count": tally[name]} for name in sorted(tally, key=lambda item: (-tally[item], item))]

    tree: dict[str, dict] = {}
    for row in rows:
        level1 = str(row.get("categoryL1") or "未分类")
        level2 = str(row.get("categoryL2") or "未分类")
        node = tree.setdefault(level1, {"value": level1, "count": 0, "children": {}})
        node["count"] += 1
        child = node["children"].setdefault(level2, {"value": level2, "count": 0})
        child["count"] += 1
    categories = [
        {
            "value": node["value"],
            "count": node["count"],
            "children": [
                child for _, child in sorted(node["children"].items(), key=lambda item: (-item[1]["count"], item[0]))
            ],
        }
        for _, node in sorted(tree.items(), key=lambda item: (-item[1]["count"], item[0]))
    ]
    return {
        "categories": categories,
        "departments": counts("departmentL1"),
        "secretLevels": counts("secretLevel"),
        "docTypes": counts("docType"),
    }
