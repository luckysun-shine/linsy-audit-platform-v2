from flask import Blueprint, request
from flask_jwt_extended import jwt_required

from app.common.errors import AppError
from app.common.response import success
from app.common.security import current_user
from app.services.neo4j_graph import Neo4jGraphService

graph_bp = Blueprint("graph", __name__)


def _require_graph_read():
    user = current_user()
    codes = set(user.permission_codes)
    if "*" in codes or "graph:read" in codes or "supervision:profile:read" in codes:
        return user
    raise AppError("PERMISSION_DENIED", "无权访问关系图谱", 403, {"required": ["graph:read"]})


@graph_bp.get("/health")
@jwt_required()
def graph_health():
    _require_graph_read()
    service = Neo4jGraphService()
    try:
        return success(service.health())
    finally:
        service.close()


@graph_bp.get("/companies/<company_id>/network")
@jwt_required()
def company_network(company_id: str):
    _require_graph_read()
    depth = request.args.get("depth", 2)
    try:
        depth_i = int(depth)
    except ValueError as exc:
        raise AppError("VALIDATION_ERROR", "depth 必须为整数", 422) from exc
    service = Neo4jGraphService()
    try:
        return success(service.company_network(company_id, depth=depth_i))
    finally:
        service.close()


@graph_bp.get("/persons/search")
@jwt_required()
def person_search():
    _require_graph_read()
    keyword = request.args.get("q") or request.args.get("keyword") or ""
    service = Neo4jGraphService()
    try:
        return success(service.search_persons(keyword))
    finally:
        service.close()


@graph_bp.get("/persons/<person_key>/network")
@jwt_required()
def person_network(person_key: str):
    _require_graph_read()
    depth = request.args.get("depth", 2)
    try:
        depth_i = int(depth)
    except ValueError as exc:
        raise AppError("VALIDATION_ERROR", "depth 必须为整数", 422) from exc
    service = Neo4jGraphService()
    try:
        return success(service.person_network(person_key, depth=depth_i))
    finally:
        service.close()
