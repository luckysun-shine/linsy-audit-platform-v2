"""IP 归属地查询结果 Excel 生成"""
from __future__ import annotations

import io
from datetime import datetime
from typing import Any, Dict, List

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font


def generate_ip_lookup_excel(
    original_df: pd.DataFrame,
    result_rows: List[Dict[str, Any]],
    ip_column: str,
    stats: Dict[str, Any],
) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = '查询结果'

    orig_cols = [str(c) for c in original_df.columns.tolist()]
    extra_cols = [
        'IP地址（规范化）',
        '国家',
        '省',
        '市',
        '区域',
        '运营商',
        '数据来源',
        '查询状态',
        '查询时间',
        '备注',
    ]
    headers = orig_cols + extra_cols
    ws.append(headers)

    for col_idx, _ in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.font = Font(bold=True)
        cell.alignment = Alignment(horizontal='center', vertical='center')

    for i, row_data in enumerate(result_rows):
        orig_values = [
            '' if pd.isna(v) else v for v in original_df.iloc[i].tolist()
        ]
        extra_values = [
            row_data.get('ip_normalized', ''),
            row_data.get('country', ''),
            row_data.get('province', ''),
            row_data.get('city', ''),
            row_data.get('area', ''),
            row_data.get('isp', ''),
            row_data.get('source_label', ''),
            row_data.get('status_label', ''),
            row_data.get('queried_at', ''),
            row_data.get('note', ''),
        ]
        ws.append(orig_values + extra_values)

    for col in ws.columns:
        max_len = 0
        col_letter = col[0].column_letter
        for cell in col:
            val = str(cell.value) if cell.value is not None else ''
            max_len = max(max_len, min(len(val), 40))
        ws.column_dimensions[col_letter].width = max(10, max_len + 2)

    info = wb.create_sheet('说明')
    info['A1'] = 'IP 归属地查询说明'
    info['A1'].font = Font(bold=True)
    lines = [
        f'生成时间：{datetime.now().strftime("%Y-%m-%d %H:%M:%S")}',
        '查询策略：优先阿里云 IP API，失败时 ip2region 离线库兜底',
        f'总行数：{stats.get("total", 0)}',
        f'离线兜底：{stats.get("offline", 0)}',
        f'阿里云：{stats.get("alicloud", 0)}',
        f'缓存命中：{stats.get("cached", 0)}',
        f'内网/无效/无信息/失败：'
        f'{stats.get("private", 0)}/{stats.get("invalid", 0)}/'
        f'{stats.get("not_found", 0)}/{stats.get("failed", 0)}',
        f'本次 API 调用：{stats.get("api_calls_used", 0)} 次',
        f'IP 列：{ip_column}',
    ]
    for i, line in enumerate(lines, start=2):
        info[f'A{i}'] = line

    bio = io.BytesIO()
    wb.save(bio)
    return bio.getvalue()
