"""门店周边竞品分析 Excel 导出"""
from __future__ import annotations

import io
from datetime import datetime
from typing import Any, Dict, List

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font


def generate_store_competitor_excel(result: Dict[str, Any]) -> bytes:
    brands: List[Dict[str, Any]] = result.get('brands_snapshot') or []
    stores: List[Dict[str, Any]] = result.get('stores') or []
    radius_m = result.get('radius_m') or 1000
    analyzed_at = result.get('analyzed_at') or datetime.now().isoformat(timespec='seconds')

    wb = Workbook()

    # —— 汇总 ——
    ws = wb.active
    ws.title = '汇总'
    headers = [
        '门店编码', '门店名称', '城市', '大区/片区', '经度', '纬度', '搜索半径(m)',
    ]
    for b in brands:
        headers.append(f'{b.get("brand_name")}数量')
    headers.extend([
        '竞品合计', '是否有竞品', '最近竞品距离(m)', '最近竞品品牌', '最近竞品名称', '分析时间',
    ])
    ws.append(headers)
    for col_idx, _ in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.font = Font(bold=True)
        cell.alignment = Alignment(horizontal='center', vertical='center')

    for store in stores:
        summary = store.get('summary') or {}
        counts = summary.get('brand_counts') or {}
        row = [
            store.get('store_code') or '',
            store.get('store_name') or '',
            store.get('city') or '',
            store.get('region') or '',
            store.get('longitude'),
            store.get('latitude'),
            radius_m,
        ]
        for b in brands:
            row.append(counts.get(b.get('brand_code'), 0))
        total = summary.get('total_count') or 0
        row.extend([
            total,
            '是' if total > 0 else '否',
            summary.get('nearest_distance_m') if summary.get('nearest_distance_m') is not None else '',
            summary.get('nearest_brand') or '',
            summary.get('nearest_name') or '',
            analyzed_at,
        ])
        ws.append(row)

    _autosize(ws)

    # —— 明细 ——
    detail = wb.create_sheet('明细')
    detail_headers = [
        '门店编码', '门店名称', '竞品品牌', '竞品名称', '距离(m)',
        '竞品地址', '竞品经度', '竞品纬度', '电话', 'POI ID', '匹配关键字', '分析时间',
    ]
    detail.append(detail_headers)
    for col_idx, _ in enumerate(detail_headers, 1):
        cell = detail.cell(row=1, column=col_idx)
        cell.font = Font(bold=True)
        cell.alignment = Alignment(horizontal='center', vertical='center')

    for store in stores:
        for poi in store.get('pois') or []:
            loc = str(poi.get('location') or '')
            parts = loc.replace('，', ',').split(',')
            poi_lng = parts[0] if len(parts) >= 1 else ''
            poi_lat = parts[1] if len(parts) >= 2 else ''
            detail.append([
                store.get('store_code') or '',
                store.get('store_name') or '',
                poi.get('brand_name') or '',
                poi.get('name') or '',
                poi.get('distance_m') if poi.get('distance_m') is not None else '',
                poi.get('address') or '',
                poi_lng,
                poi_lat,
                poi.get('tel') or '',
                poi.get('poi_id') or '',
                poi.get('matched_keyword') or '',
                analyzed_at,
            ])
    _autosize(detail)

    # —— 任务说明 ——
    info = wb.create_sheet('任务说明')
    info['A1'] = '门店周边竞品分析说明'
    info['A1'].font = Font(bold=True)
    lines = [
        f'生成时间：{datetime.now().strftime("%Y-%m-%d %H:%M:%S")}',
        f'分析时间：{analyzed_at}',
        f'搜索半径：{radius_m} 米（1km）',
        f'坐标系：高德 GCJ-02（请确认导入坐标同为 GCJ-02）',
        f'数据接口：高德 Web 服务周边搜索 /v3/place/around',
        f'源文件：{result.get("source_filename") or ""}',
        f'门店数：{(result.get("stats") or {}).get("stores_done", len(stores))}',
        f'API 调用：{(result.get("stats") or {}).get("api_calls", 0)}',
        f'缓存命中：{(result.get("stats") or {}).get("cache_hits", 0)}',
        '品牌快照：',
    ]
    for b in brands:
        kws = '、'.join(b.get('keywords') or [])
        lines.append(f'  - {b.get("brand_name")}（{b.get("brand_code")}）：{kws}')
    for i, line in enumerate(lines, start=2):
        info[f'A{i}'] = line
    info.column_dimensions['A'].width = 80

    bio = io.BytesIO()
    wb.save(bio)
    return bio.getvalue()


def _autosize(ws):
    for col in ws.columns:
        max_len = 0
        col_letter = col[0].column_letter
        for cell in col:
            val = str(cell.value) if cell.value is not None else ''
            max_len = max(max_len, min(len(val), 40))
        ws.column_dimensions[col_letter].width = max(10, max_len + 2)
