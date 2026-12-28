from __future__ import annotations

import hashlib
import json
import os
import re
from copy import deepcopy
from functools import lru_cache
from pathlib import Path


CATALOG_PATH = Path(__file__).resolve().parents[1] / "data" / "position_skill_catalog.json"
CATEGORY_BY_DIR = {
    "shared-skills": "shared",
    "audit-skills": "audit",
    "supervision-skills": "supervision",
}
CATEGORY_LABELS = {"shared": "公共", "audit": "审计", "supervision": "监察"}
LAYOUTS = {
    "audit-generate-report": {"label": "林氏家居报告模板", "note": "正式报告套用此 Word 模板。底稿不使用这份模板。"},
    "supervision-draft-case-report": {"label": "林氏家居报告模板", "note": "正式报告套用此 Word 模板。底稿不使用这份模板。"},
    "audit-build-project-presentation": {"label": "林氏家居PPT模板", "note": "项目汇报和培训课件套用此 PPT 模板。"},
    "anti-fraud-training-and-awareness": {"label": "林氏家居PPT模板", "note": "项目汇报和培训课件套用此 PPT 模板。"},
}


class SkillPackError(ValueError):
    pass


def skill_pack_root() -> Path | None:
    candidates: list[Path] = []
    env_root = str(os.environ.get("SKILL_PACK_DIR") or "").strip()
    if env_root:
        candidates.append(Path(env_root))
    here = Path(__file__).resolve()
    candidates.extend(
        [
            Path("/app/skill_pack"),
            here.parents[1] / "data" / "audit-supervision-skill-pack",
        ]
    )
    for parent in here.parents:
        candidates.extend(
            [
                parent / "docs" / "audit-supervision-skill-pack",
                parent / "linsy_sj_skill" / "audit-supervision-skill-pack",
                parent.parent / "linsy_sj_skill" / "audit-supervision-skill-pack",
            ]
        )
    for path in candidates:
        if path.is_dir() and (path / "manifest.json").is_file():
            return path
    return None


def load_position_skill_catalog() -> dict:
    root = skill_pack_root()
    if root is not None:
        return parse_skill_pack(root)
    return _load_bundled_catalog()


def parse_skill_pack(root: Path) -> dict:
    manifest = _read_json(root / "manifest.json")
    release = _read_json(root / "release-manifest.json")
    profiles_doc = _read_json(root / "role-profiles" / "profiles.json")
    if not isinstance(manifest.get("skills"), list) or not manifest["skills"]:
        raise SkillPackError("manifest.json 没有技能清单")
    release_by_key = {item["skill_id"]: item for item in release.get("skills") or [] if item.get("skill_id")}
    skills: list[dict] = []
    seen: set[str] = set()
    for index, item in enumerate(manifest["skills"]):
        skill_key = str(item.get("skill_id") or "").strip()
        rel = str(item.get("path") or "").strip()
        if not skill_key or not rel or skill_key in seen:
            raise SkillPackError(f"技能清单条目不完整或重复：{skill_key or index}")
        seen.add(skill_key)
        if ".." in Path(rel).parts:
            raise SkillPackError(f"技能路径不合法：{skill_key}")
        folder = root / rel
        if not folder.is_dir():
            raise SkillPackError(f"技能目录不存在：{skill_key}")
        category = CATEGORY_BY_DIR.get(rel.split("/")[0])
        if not category:
            raise SkillPackError(f"无法识别技能类别：{skill_key}")
        released = release_by_key.get(skill_key)
        if not released:
            raise SkillPackError(f"发布清单缺少技能：{skill_key}")
        skill_md = _read_text(folder / "SKILL.md")
        meta, body = _split_frontmatter(skill_md)
        fields_path = folder / "references" / "required-fields.json"
        fields_doc = _read_json(fields_path) if fields_path.is_file() else {"fields": []}
        agent_path = folder / "agents" / "openai.yaml"
        agent_text = agent_path.read_text(encoding="utf-8") if agent_path.is_file() else ""
        declared_hash = str(released.get("sha256_tree") or "")
        actual_hash = directory_tree_hash(folder)
        if declared_hash and declared_hash != actual_hash:
            raise SkillPackError(f"技能 {skill_key} 的发布清单哈希与目录不一致")
        skills.append(
            {
                "skillKey": skill_key,
                "displayName": _display_name(agent_text, body, skill_key),
                "category": category,
                "categoryLabel": CATEGORY_LABELS[category],
                "version": str(item.get("version") or manifest.get("version") or ""),
                "description": str(meta.get("description") or "").strip(),
                "body": body.strip(),
                "inputFields": list(fields_doc.get("fields") or []),
                "outputNotes": _section(body, "输出要求"),
                "safetyNotes": _section(body, "安全边界"),
                "mcpTools": _logical_tools(body),
                "applicableProfiles": [str(name) for name in item.get("applicable_profiles") or []],
                "treeHash": actual_hash,
                "layout": LAYOUTS.get(skill_key),
                "sortOrder": index,
            }
        )
    if not isinstance(profiles_doc, dict) or not profiles_doc:
        raise SkillPackError("岗位画像为空")
    profiles: list[dict] = []
    assembled: dict[str, set[str]] = {skill["skillKey"]: set() for skill in skills}
    skill_keys = {skill["skillKey"] for skill in skills}
    for index, (profile_key, payload) in enumerate(profiles_doc.items()):
        keys = [str(name) for name in (payload.get("skills") or [])]
        missing = [name for name in keys if name not in skill_keys]
        if missing:
            raise SkillPackError(f"岗位 {profile_key} 引用了不存在的技能：{missing[0]}")
        profiles.append(
            {
                "profileKey": str(profile_key),
                "displayName": str(payload.get("display_name") or profile_key),
                "knowledgeDomains": [str(name) for name in (payload.get("knowledge_domains") or [])],
                "skillKeys": keys,
                "sortOrder": index,
            }
        )
        for skill_key in keys:
            assembled[skill_key].add(str(profile_key))
    profile_names = {item["profileKey"]: item["displayName"] for item in profiles}
    for skill in skills:
        keys = skill["applicableProfiles"] or sorted(assembled[skill["skillKey"]])
        skill["applicableProfiles"] = keys
        skill["profiles"] = [{"profileKey": key, "displayName": profile_names.get(key, key)} for key in keys]
    return {
        "source": "mingjian-skill-pack",
        "complete": True,
        "expectedSkillCount": len(skills),
        "package": {
            "name": str(manifest.get("package") or root.name),
            "version": str(manifest.get("version") or release.get("version") or ""),
            "releaseChannel": str(release.get("release_status") or "development"),
            "signatureStatus": str((release.get("skills") or [{}])[0].get("signature_status") or "unsigned-development"),
            "skillCount": len(skills),
            "profileCount": len(profiles),
        },
        "profiles": profiles,
        "skills": skills,
        "sourceNote": "技能目录同步自明鉴审监岗位技能包，本平台只提供查看、申请和技能需求。",
    }


@lru_cache(maxsize=1)
def _load_bundled_catalog() -> dict:
    if not CATALOG_PATH.is_file():
        return {
            "source": "missing",
            "complete": False,
            "expectedSkillCount": 46,
            "package": {"name": "audit-supervision-skill-pack", "version": "0.2.0", "skillCount": 0, "profileCount": 0},
            "profiles": [],
            "skills": [],
            "sourceNote": "尚未接入明鉴岗位技能包。",
        }
    payload = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or not isinstance(payload.get("skills"), list):
        raise SkillPackError("岗位技能目录数据格式不正确")
    return payload


def catalog_skills() -> list[dict]:
    return deepcopy(load_position_skill_catalog().get("skills") or [])


def catalog_skill(skill_key: str) -> dict | None:
    return next((item for item in catalog_skills() if item.get("skillKey") == skill_key), None)


def directory_tree_hash(path: Path) -> str:
    digest = hashlib.sha256()
    files = sorted(
        (item for item in path.rglob("*") if item.is_file() and "__pycache__" not in item.parts),
        key=lambda item: item.relative_to(path).as_posix(),
    )
    for file in files:
        relative = file.relative_to(path).as_posix().encode("utf-8")
        data = file.read_bytes()
        digest.update(len(relative).to_bytes(4, "big"))
        digest.update(relative)
        digest.update(len(data).to_bytes(8, "big"))
        digest.update(data)
    return digest.hexdigest()


def _read_json(path: Path) -> dict:
    if not path.is_file():
        raise SkillPackError(f"缺少文件：{path.name}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SkillPackError(f"无法解析 {path.name}") from exc
    if not isinstance(data, dict):
        raise SkillPackError(f"{path.name} 不是对象")
    return data


def _read_text(path: Path) -> str:
    if not path.is_file():
        raise SkillPackError(f"缺少文件：{path.name}")
    return path.read_text(encoding="utf-8")


def _split_frontmatter(text: str) -> tuple[dict[str, str], str]:
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end < 0:
        return {}, text
    raw = text[3:end]
    body = text[end + 4 :]
    meta: dict[str, str] = {}
    for line in raw.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        meta[key.strip()] = value.strip().strip('"').strip("'")
    return meta, body.lstrip("\n")


def _section(body: str, title: str) -> str:
    marker = f"## {title}"
    start = body.find(marker)
    if start < 0:
        return ""
    rest = body[start + len(marker) :]
    nxt = rest.find("\n## ")
    chunk = rest if nxt < 0 else rest[:nxt]
    return chunk.strip()


def _logical_tools(body: str) -> list[str]:
    block = _section(body, "数据获取")
    names: list[str] = []
    for line in block.splitlines():
        match = re.match(r"^-\s+`([a-zA-Z][a-zA-Z0-9_-]*)`", line.strip())
        if match:
            names.append(match.group(1))
    return names


def _display_name(agent_text: str, body: str, fallback: str) -> str:
    match = re.search(r'(?m)^display_name:\s*"([^"]+)"', agent_text)
    if match:
        return match.group(1).strip()
    heading = re.search(r"(?m)^#\s+(.+)$", body)
    if heading:
        return heading.group(1).strip()
    return fallback
