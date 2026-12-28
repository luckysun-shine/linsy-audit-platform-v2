from __future__ import annotations

import logging
import os
from typing import Any

logger = logging.getLogger(__name__)


def _config() -> dict:
    return {
        "uri": os.getenv("NEO4J_URI", "").strip(),
        "user": os.getenv("NEO4J_USER", "neo4j").strip() or "neo4j",
        "password": os.getenv("NEO4J_PASSWORD", "").strip(),
        "database": os.getenv("NEO4J_DATABASE", "neo4j").strip() or "neo4j",
    }


class Neo4jGraphService:
    """Minimal Neo4j adapter for health + company/person network (depth ≤ 2)."""

    def __init__(self):
        self.config = _config()
        self.driver = None
        if not self.config["uri"] or not self.config["password"]:
            return
        try:
            from neo4j import GraphDatabase

            self.driver = GraphDatabase.driver(
                self.config["uri"],
                auth=(self.config["user"], self.config["password"]),
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Neo4j driver init failed: %s", exc)
            self.driver = None

    def close(self) -> None:
        if self.driver:
            self.driver.close()
            self.driver = None

    def _session(self):
        if not self.driver:
            return None
        database = self.config["database"]
        try:
            return self.driver.session(database=database)
        except TypeError:
            return self.driver.session()

    @staticmethod
    def _json_safe(value: Any) -> Any:
        if value is None or isinstance(value, (str, int, float, bool)):
            return value
        if isinstance(value, dict):
            return {k: Neo4jGraphService._json_safe(v) for k, v in value.items()}
        if isinstance(value, (list, tuple, set)):
            return [Neo4jGraphService._json_safe(v) for v in value]
        if hasattr(value, "iso_format"):
            try:
                return value.iso_format()
            except Exception:  # noqa: BLE001
                pass
        return str(value)

    def health(self) -> dict:
        if not self.config["uri"]:
            return {"status": "DOWN", "configured": False, "message": "未配置 NEO4J_URI"}
        if not self.driver:
            return {"status": "DOWN", "configured": True, "message": "Neo4j 驱动未连接"}
        try:
            with self._session() as session:
                row = session.run("RETURN 1 AS ok").single()
                ok = bool(row and row.get("ok") == 1)
            return {
                "status": "UP" if ok else "DOWN",
                "configured": True,
                "uri": self.config["uri"],
                "database": self.config["database"],
                "message": "连接正常" if ok else "探测失败",
            }
        except Exception as exc:  # noqa: BLE001
            logger.warning("Neo4j health failed: %s", exc)
            return {"status": "DOWN", "configured": True, "message": str(exc)[:300]}

    def _build_graph(self, nodes, relationships, focus_id: str | None = None) -> dict:
        node_payload = []
        for node in nodes or []:
            labels = list(getattr(node, "labels", []) or [])
            props = self._json_safe(dict(node))
            node_id = props.get("company_id") or props.get("person_key") or props.get("id") or str(getattr(node, "element_id", id(node)))
            node_payload.append({
                "id": str(node_id),
                "labels": labels,
                "name": props.get("name") or props.get("company_name") or props.get("person_name") or str(node_id),
                "properties": props,
                "focus": str(node_id) == str(focus_id) if focus_id else False,
            })
        edge_payload = []
        for rel in relationships or []:
            start = getattr(rel, "start_node", None)
            end = getattr(rel, "end_node", None)
            start_props = dict(start) if start is not None else {}
            end_props = dict(end) if end is not None else {}
            source = start_props.get("company_id") or start_props.get("person_key") or start_props.get("id") or str(getattr(start, "element_id", ""))
            target = end_props.get("company_id") or end_props.get("person_key") or end_props.get("id") or str(getattr(end, "element_id", ""))
            edge_payload.append({
                "id": str(getattr(rel, "element_id", id(rel))),
                "type": getattr(rel, "type", "RELATED"),
                "source": str(source),
                "target": str(target),
                "properties": self._json_safe(dict(rel)),
            })
        return {"nodes": node_payload, "edges": edge_payload, "nodeCount": len(node_payload), "edgeCount": len(edge_payload)}

    def company_network(self, company_id: str, depth: int = 2) -> dict:
        if not self.driver:
            return {"available": False, "message": "Neo4j 未连接", "graph": {"nodes": [], "edges": []}}
        safe_depth = max(1, min(int(depth or 2), 2))
        try:
            with self._session() as session:
                exists = session.run(
                    "MATCH (c:Company {company_id: $company_id}) RETURN c LIMIT 1",
                    company_id=company_id,
                ).single()
                if not exists:
                    return {"available": True, "message": "公司不存在", "graph": {"nodes": [], "edges": []}}
                query = f"""
                MATCH (c:Company {{company_id: $company_id}})
                OPTIONAL MATCH path=(c)-[:EMPLOYS|OWNS|BENEFITS_FROM|INVESTS_IN|RELATED_TO|CONTROLS|SAME_LEGAL_PERSON*1..{safe_depth}]-(n)
                WITH c, collect(DISTINCT n) AS ns, collect(path) AS paths
                WITH c, [x IN ns WHERE x IS NOT NULL] + [c] AS nodes, paths
                UNWIND CASE WHEN size(paths) = 0 THEN [null] ELSE paths END AS p
                UNWIND CASE WHEN p IS NULL THEN [null] ELSE relationships(p) END AS rel
                WITH nodes, [r IN collect(DISTINCT rel) WHERE r IS NOT NULL] AS relationships
                RETURN nodes, relationships
                """
                row = session.run(query, company_id=company_id).single()
                graph = self._build_graph(
                    row["nodes"] if row else [],
                    row["relationships"] if row else [],
                    focus_id=company_id,
                )
                return {"available": True, "message": "ok", "companyId": company_id, "depth": safe_depth, "graph": graph}
        except Exception as exc:  # noqa: BLE001
            logger.exception("company network failed")
            return {"available": False, "message": str(exc)[:300], "graph": {"nodes": [], "edges": []}}

    def search_persons(self, keyword: str, limit: int = 20) -> dict:
        if not self.driver:
            return {"available": False, "message": "Neo4j 未连接", "items": []}
        key = str(keyword or "").strip()
        if not key:
            return {"available": True, "items": []}
        try:
            with self._session() as session:
                rows = session.run(
                    """
                    MATCH (p:Person)
                    WHERE p.name CONTAINS $keyword OR p.person_name CONTAINS $keyword
                       OR p.mobile CONTAINS $keyword OR p.phone CONTAINS $keyword
                    RETURN p LIMIT $limit
                    """,
                    keyword=key,
                    limit=max(1, min(int(limit or 20), 50)),
                )
                items = []
                for row in rows:
                    props = self._json_safe(dict(row["p"]))
                    items.append({
                        "id": props.get("person_key") or props.get("id") or props.get("name"),
                        "name": props.get("name") or props.get("person_name") or "",
                        "mobile": props.get("mobile") or props.get("phone") or "",
                        "properties": props,
                    })
                return {"available": True, "items": items}
        except Exception as exc:  # noqa: BLE001
            logger.exception("person search failed")
            return {"available": False, "message": str(exc)[:300], "items": []}

    def person_network(self, person_key: str, depth: int = 2) -> dict:
        if not self.driver:
            return {"available": False, "message": "Neo4j 未连接", "graph": {"nodes": [], "edges": []}}
        safe_depth = max(1, min(int(depth or 2), 2))
        try:
            with self._session() as session:
                exists = session.run(
                    """
                    MATCH (p:Person)
                    WHERE p.person_key = $key OR p.id = $key OR p.name = $key
                    RETURN p LIMIT 1
                    """,
                    key=person_key,
                ).single()
                if not exists:
                    return {"available": True, "message": "自然人不存在", "graph": {"nodes": [], "edges": []}}
                query = f"""
                MATCH (p:Person)
                WHERE p.person_key = $key OR p.id = $key OR p.name = $key
                OPTIONAL MATCH path=(p)-[:EMPLOYS|OWNS|BENEFITS_FROM|INVESTS_IN|RELATED_TO|CONTROLS|SAME_LEGAL_PERSON*1..{safe_depth}]-(n)
                WITH p, collect(DISTINCT n) AS ns, collect(path) AS paths
                WITH p, [x IN ns WHERE x IS NOT NULL] + [p] AS nodes, paths
                UNWIND CASE WHEN size(paths) = 0 THEN [null] ELSE paths END AS path_item
                UNWIND CASE WHEN path_item IS NULL THEN [null] ELSE relationships(path_item) END AS rel
                WITH nodes, [r IN collect(DISTINCT rel) WHERE r IS NOT NULL] AS relationships
                RETURN nodes, relationships
                """
                row = session.run(query, key=person_key).single()
                graph = self._build_graph(row["nodes"] if row else [], row["relationships"] if row else [], focus_id=person_key)
                return {"available": True, "message": "ok", "personKey": person_key, "depth": safe_depth, "graph": graph}
        except Exception as exc:  # noqa: BLE001
            logger.exception("person network failed")
            return {"available": False, "message": str(exc)[:300], "graph": {"nodes": [], "edges": []}}

    def ensure_indexes(self) -> dict:
        if not self.driver:
            return {"ok": False, "message": "Neo4j 未连接"}
        statements = [
            "CREATE CONSTRAINT company_id_unique IF NOT EXISTS FOR (c:Company) REQUIRE c.company_id IS UNIQUE",
            "CREATE CONSTRAINT person_key_unique IF NOT EXISTS FOR (p:Person) REQUIRE p.person_key IS UNIQUE",
            "CREATE INDEX company_name_index IF NOT EXISTS FOR (c:Company) ON (c.name)",
            "CREATE INDEX person_name_index IF NOT EXISTS FOR (p:Person) ON (p.name)",
        ]
        applied = []
        with self._session() as session:
            for stmt in statements:
                try:
                    session.run(stmt)
                    applied.append(stmt)
                except Exception as exc:  # noqa: BLE001
                    logger.warning("index/constraint skipped: %s (%s)", stmt, exc)
        return {"ok": True, "applied": len(applied), "statements": applied}
