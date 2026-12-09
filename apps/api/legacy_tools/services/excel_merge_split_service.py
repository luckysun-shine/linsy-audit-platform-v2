"""
Excel / CSV 整合与拆分：纯逻辑，供路由层调用。
支持标准 xlsx 与 csv（首行或指定行为表头）；xlsx 不处理宏与复杂合并单元格。
"""
from __future__ import annotations

import io
import re
import zipfile
from typing import Any, Dict, List, Tuple, Union

import pandas as pd

ALLOWED_EXTENSIONS = {".xlsx", ".csv"}
CSV_VIRTUAL_SHEET_NAME = "数据（CSV）"
MAX_SPLIT_FILES = 500
SAFE_NAME_MAX = 80


def _sanitize_filename_part(value: Any) -> str:
    s = str(value).strip()
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", s)
    s = s.replace("\n", "_").replace("\r", "_")
    if not s:
        s = "empty"
    return s[:SAFE_NAME_MAX]


def is_csv_filename(filename: str) -> bool:
    return filename.lower().endswith(".csv")


def read_csv_bytes(data: bytes, header_row: int) -> pd.DataFrame:
    """按与 Excel 相同的 header 行语义读取 CSV；依次尝试常见中文编码。"""
    bio = io.BytesIO(data)
    last_err: Exception | None = None
    for encoding in ("utf-8-sig", "utf-8", "gbk", "gb18030"):
        bio.seek(0)
        try:
            return pd.read_csv(bio, header=header_row, dtype=object, encoding=encoding)
        except UnicodeDecodeError as e:
            last_err = e
            continue
    bio.seek(0)
    try:
        return pd.read_csv(bio, header=header_row, dtype=object, encoding="latin-1")
    except Exception as e:
        if last_err:
            raise ValueError(f"无法解析 CSV 编码，请尝试将文件另存为 UTF-8：{last_err}") from e
        raise ValueError(f"无法解析 CSV：{e}") from e


def read_table(
    data: bytes,
    filename: str,
    sheet: Union[int, str],
    header_row: int,
) -> pd.DataFrame:
    """根据扩展名读取为 DataFrame（CSV 忽略 sheet）。"""
    if is_csv_filename(filename):
        return read_csv_bytes(data, header_row)
    bio = io.BytesIO(data)
    return pd.read_excel(
        bio,
        sheet_name=sheet,
        header=header_row,
        dtype=object,
        engine="openpyxl",
    )


def inspect_table_file(
    file_bytes: bytes,
    filename: str,
    preview_rows: int = 8,
    header_row: int = 0,
) -> Dict[str, Any]:
    """返回结构：xlsx 含多 sheets；csv 为单虚拟 sheet。"""
    if is_csv_filename(filename):
        df = read_csv_bytes(file_bytes, header_row)
        cols = [str(c) for c in df.columns.tolist()]
        prev = df.head(preview_rows)
        preview = prev.astype(str).where(prev.notna(), "").values.tolist()
        return {
            "filename": filename,
            "format": "csv",
            "sheets": [
                {
                    "name": CSV_VIRTUAL_SHEET_NAME,
                    "columns": cols,
                    "rowCount": int(len(df)),
                    "preview": preview,
                }
            ],
        }

    bio = io.BytesIO(file_bytes)
    xl = pd.ExcelFile(bio, engine="openpyxl")
    sheets_out: List[Dict[str, Any]] = []
    for name in xl.sheet_names:
        df = pd.read_excel(
            xl,
            sheet_name=name,
            header=header_row,
            dtype=object,
            engine="openpyxl",
        )
        cols = [str(c) for c in df.columns.tolist()]
        prev = df.head(preview_rows)
        preview = prev.astype(str).where(prev.notna(), "").values.tolist()
        sheets_out.append(
            {
                "name": name,
                "columns": cols,
                "rowCount": int(len(df)),
                "preview": preview,
            }
        )
    return {"filename": filename, "format": "xlsx", "sheets": sheets_out}


def merge_files_vertical(
    file_items: List[Tuple[str, bytes, Union[int, str]]],
    header_row: int = 0,
    add_source_column: bool = True,
    column_mode: str = "union",
) -> Tuple[bytes, str]:
    """
    多个 xlsx / csv 纵向合并为一张表，输出为 xlsx。
    file_items: (原始文件名, 文件字节, sheet 索引或名称；CSV 时该字段忽略)
    column_mode: union | intersection
    """
    if not file_items:
        raise ValueError("请至少上传一个表格文件")

    frames: List[pd.DataFrame] = []
    for orig_name, data, sheet in file_items:
        df = read_table(data, orig_name, sheet, header_row)
        if add_source_column:
            df = df.copy()
            df.insert(0, "__来源文件__", orig_name)
        frames.append(df)

    if column_mode == "intersection":
        common = set(frames[0].columns)
        for f in frames[1:]:
            common &= set(f.columns)
        if not common:
            raise ValueError("交集模式下各文件没有共同列，请改用「并集列」或检查表头")
        cols = [c for c in frames[0].columns if c in common]
        frames = [f.loc[:, cols] for f in frames]
        out = pd.concat(frames, axis=0, ignore_index=True, sort=False)
    else:
        out = pd.concat(frames, axis=0, ignore_index=True, sort=False)

    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        out.to_excel(writer, index=False, sheet_name="合并结果")
    buf.seek(0)
    return buf.read(), "合并结果.xlsx"


def _zip_part_bytes(df: pd.DataFrame, as_csv: bool) -> bytes:
    bio = io.BytesIO()
    if as_csv:
        df.to_csv(bio, index=False, encoding="utf-8-sig")
    else:
        with pd.ExcelWriter(bio, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name="数据")
    return bio.getvalue()


def split_by_column(
    file_bytes: bytes,
    filename: str,
    sheet: Union[int, str],
    header_row: int,
    split_column: str,
) -> Tuple[bytes, str]:
    df = read_table(file_bytes, filename, sheet, header_row)
    if split_column not in df.columns:
        stripped = {str(c).strip(): c for c in df.columns}
        key = split_column.strip()
        if key in stripped:
            split_column = stripped[key]
        else:
            raise ValueError(f"未找到列「{split_column}」，当前列为：{list(df.columns)}")

    groups = df.groupby(split_column, dropna=False)
    n = groups.ngroups
    if n > MAX_SPLIT_FILES:
        raise ValueError(f"按列拆分后文件数过多（{n}），上限为 {MAX_SPLIT_FILES}，请筛选数据后再试")

    as_csv = is_csv_filename(filename)
    ext = ".csv" if as_csv else ".xlsx"

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        used_names = set()
        for val, part in groups:
            part_name = _sanitize_filename_part(val)
            fname = f"{part_name}{ext}"
            i = 1
            while fname in used_names:
                fname = f"{part_name}_{i}{ext}"
                i += 1
            used_names.add(fname)
            zf.writestr(fname, _zip_part_bytes(part, as_csv))
    buf.seek(0)
    return buf.read(), "按列拆分.zip"


def split_by_rows(
    file_bytes: bytes,
    filename: str,
    sheet: Union[int, str],
    header_row: int,
    rows_per_file: int,
) -> Tuple[bytes, str]:
    if rows_per_file < 1:
        raise ValueError("每个文件的行数必须大于 0")

    df = read_table(file_bytes, filename, sheet, header_row)
    n = len(df)
    if n == 0:
        raise ValueError("没有数据行可拆分")

    parts = []
    for start in range(0, n, rows_per_file):
        parts.append(df.iloc[start : start + rows_per_file])

    if len(parts) > MAX_SPLIT_FILES:
        raise ValueError(f"拆分文件数过多（{len(parts)}），上限 {MAX_SPLIT_FILES}，请增大每份行数")

    as_csv = is_csv_filename(filename)
    ext = ".csv" if as_csv else ".xlsx"

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for idx, part in enumerate(parts, start=1):
            fname = f"part_{idx:04d}{ext}"
            zf.writestr(fname, _zip_part_bytes(part, as_csv))
    buf.seek(0)
    return buf.read(), "按行拆分.zip"


def split_by_sheets(file_bytes: bytes, filename: str, header_row: int) -> Tuple[bytes, str]:
    if is_csv_filename(filename):
        raise ValueError("CSV 仅含单张表，不支持「按工作表拆分」，请改用 xlsx 或选择按列/按行拆分")

    xl = pd.ExcelFile(io.BytesIO(file_bytes), engine="openpyxl")
    if len(xl.sheet_names) > MAX_SPLIT_FILES:
        raise ValueError(f"工作表数量超过上限 {MAX_SPLIT_FILES}")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        used = set()
        for sheet_name in xl.sheet_names:
            df = pd.read_excel(
                xl,
                sheet_name=sheet_name,
                header=header_row,
                dtype=object,
                engine="openpyxl",
            )
            base = _sanitize_filename_part(sheet_name) + ".xlsx"
            fname = base
            i = 1
            while fname in used:
                fname = _sanitize_filename_part(sheet_name) + f"_{i}.xlsx"
                i += 1
            used.add(fname)
            zf.writestr(fname, _zip_part_bytes(df, as_csv=False))
    buf.seek(0)
    return buf.read(), "按工作表拆分.zip"


# 兼容旧代码仍从本模块 import inspect_workbook 的情况
inspect_workbook = inspect_table_file
