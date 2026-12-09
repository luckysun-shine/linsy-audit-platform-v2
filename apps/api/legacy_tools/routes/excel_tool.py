"""
审监工具：Excel 表格整合 / 拆分
"""
import io
import json
from typing import List, Tuple, Union

from flask import Blueprint, jsonify, request, send_file
from flask_jwt_extended import jwt_required

from services.excel_merge_split_service import (
    ALLOWED_EXTENSIONS,
    inspect_table_file,
    merge_files_vertical,
    split_by_column,
    split_by_rows,
    split_by_sheets,
)

excel_tool_bp = Blueprint("excel_tool", __name__)

MAX_SINGLE = 300 * 1024 * 1024  # 300MB
MAX_MERGE_FILES = 25
MAX_INSPECT_FILES = 25


def _ext_ok(name: str) -> bool:
    if not name:
        return False
    low = name.lower()
    return any(low.endswith(ext) for ext in ALLOWED_EXTENSIONS)


def _validate_table_file(storage) -> Tuple[bytes, str, str]:
    if not storage or not storage.filename:
        return b"", "", "文件名为空"
    if not _ext_ok(storage.filename):
        return b"", "", "仅支持 .xlsx 或 .csv 格式"
    raw = storage.read()
    if len(raw) == 0:
        return b"", "", "文件为空"
    if len(raw) > MAX_SINGLE:
        return b"", "", f"单个文件不能超过 {MAX_SINGLE // 1024 // 1024}MB"
    return raw, storage.filename, ""


@excel_tool_bp.route("/inspect", methods=["POST"])
@jwt_required()
def inspect():
    """解析上传的 xlsx / csv：各 Sheet（CSV 为单表）列名与少量预览。"""
    files = request.files.getlist("files")
    if not files:
        return jsonify({"code": 400, "message": "请上传至少一个文件"}), 400

    header_row_raw = request.form.get("headerRow", "0")
    try:
        header_row = int(header_row_raw)
    except ValueError:
        return jsonify({"code": 400, "message": "headerRow 必须为整数"}), 400
    if header_row < 0 or header_row > 50:
        return jsonify({"code": 400, "message": "表头行号应在 0～50 之间"}), 400

    if len(files) > MAX_INSPECT_FILES:
        return jsonify({"code": 400, "message": f"一次最多解析 {MAX_INSPECT_FILES} 个文件"}), 400

    results = []
    for f in files:
        data, name, err = _validate_table_file(f)
        if err:
            return jsonify({"code": 400, "message": f"{name or '文件'}: {err}"}), 400
        try:
            info = inspect_table_file(data, name, preview_rows=8, header_row=header_row)
            results.append(info)
        except Exception as e:
            return jsonify({"code": 400, "message": f"解析失败（{name}）: {str(e)}"}), 400

    return jsonify({"code": 200, "message": "ok", "data": {"files": results, "headerRow": header_row}})


@excel_tool_bp.route("/merge", methods=["POST"])
@jwt_required()
def merge():
    """多文件纵向合并。"""
    files = request.files.getlist("files")
    if not files or len(files) < 1:
        return jsonify({"code": 400, "message": "请上传至少一个表格文件（.xlsx 或 .csv）"}), 400
    if len(files) > MAX_MERGE_FILES:
        return jsonify({"code": 400, "message": f"一次最多合并 {MAX_MERGE_FILES} 个文件"}), 400

    raw_cfg = request.form.get("config") or "{}"
    try:
        cfg = json.loads(raw_cfg)
    except json.JSONDecodeError:
        return jsonify({"code": 400, "message": "config 不是合法 JSON"}), 400

    header_row = int(cfg.get("headerRow", 0))
    if header_row < 0 or header_row > 50:
        return jsonify({"code": 400, "message": "表头行号应在 0～50 之间"}), 400

    add_source = bool(cfg.get("addSourceColumn", True))
    column_mode = cfg.get("columnMode", "union")
    if column_mode not in ("union", "intersection"):
        return jsonify({"code": 400, "message": "columnMode 仅支持 union 或 intersection"}), 400

    global_sheet = cfg.get("sheet", 0)
    per_file = cfg.get("perFileSheet")

    items: List[Tuple[str, bytes, Union[int, str]]] = []
    for idx, f in enumerate(files):
        data, name, err = _validate_table_file(f)
        if err:
            return jsonify({"code": 400, "message": f"{name or '文件'}: {err}"}), 400

        if isinstance(per_file, list) and idx < len(per_file):
            sheet = per_file[idx]
        else:
            sheet = global_sheet

        if isinstance(sheet, str) and sheet.isdigit():
            sheet = int(sheet)

        items.append((name, data, sheet))

    try:
        out_bytes, download_name = merge_files_vertical(
            items,
            header_row=header_row,
            add_source_column=add_source,
            column_mode=column_mode,
        )
    except Exception as e:
        return jsonify({"code": 400, "message": str(e)}), 400

    return send_file(
        io.BytesIO(out_bytes),
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name=download_name,
    )


@excel_tool_bp.route("/split", methods=["POST"])
@jwt_required()
def split():
    """单文件拆分。"""
    f = request.files.get("file")
    data, name, err = _validate_table_file(f)
    if err:
        return jsonify({"code": 400, "message": err}), 400

    raw_cfg = request.form.get("config") or "{}"
    try:
        cfg = json.loads(raw_cfg)
    except json.JSONDecodeError:
        return jsonify({"code": 400, "message": "config 不是合法 JSON"}), 400

    mode = cfg.get("mode", "by_sheet")
    header_row = int(cfg.get("headerRow", 0))
    if header_row < 0 or header_row > 50:
        return jsonify({"code": 400, "message": "表头行号应在 0～50 之间"}), 400

    sheet = cfg.get("sheet", 0)
    if isinstance(sheet, str) and sheet.isdigit():
        sheet = int(sheet)

    try:
        if mode == "by_column":
            col = cfg.get("splitColumn")
            if not col:
                return jsonify({"code": 400, "message": "请指定 splitColumn"}), 400
            out_bytes, download_name = split_by_column(data, name, sheet, header_row, col)
            mimetype = "application/zip"
        elif mode == "by_rows":
            rpf = int(cfg.get("rowsPerFile", 5000))
            out_bytes, download_name = split_by_rows(data, name, sheet, header_row, rpf)
            mimetype = "application/zip"
        elif mode == "by_sheet":
            out_bytes, download_name = split_by_sheets(data, name, header_row)
            mimetype = "application/zip"
        else:
            return jsonify({"code": 400, "message": "mode 仅支持 by_column / by_rows / by_sheet"}), 400
    except Exception as e:
        return jsonify({"code": 400, "message": str(e)}), 400

    return send_file(
        io.BytesIO(out_bytes),
        mimetype=mimetype,
        as_attachment=True,
        download_name=download_name,
    )
