#!/usr/bin/env python3
"""从源库抽样迁移报表底表到本机 MySQL（够开发联调，非全量）。

用法（在仓库根目录）:
  apps/api/.venv/bin/python scripts/migrate_report_sample_data.py
  apps/api/.venv/bin/python scripts/migrate_report_sample_data.py --dry-run
  apps/api/.venv/bin/python scripts/migrate_report_sample_data.py --only travel-skip,employee-attendance

连接信息通过环境变量提供：
  SRC_HOST=源库地址 SRC_USER=root SRC_PASSWORD=...
  DST_HOST=127.0.0.1 DST_USER=root DST_PASSWORD=...
"""

from __future__ import annotations

import argparse
import os
import sys
from dataclasses import dataclass
from typing import Any

import pymysql
from pymysql.connections import Connection


@dataclass(frozen=True)
class TableJob:
    key: str
    report: str
    schema: str
    table: str
    # SQL fragment after WHERE（不含 WHERE 关键字）；None 表示全表但受 limit 限制
    where: str | None
    limit: int
    note: str = ""


# 与旧项目 backend/models/*_report.py 底表对齐；limit 控制本机体积。
JOBS: list[TableJob] = [
    TableJob(
        "employee-attendance",
        "员工全面考勤报表",
        "考勤分析",
        "员工报告-员工月度全面考勤详情",
        "`月份` IN ('202607','202606','202605')",
        12000,
        "近 3 个月月度考勤",
    ),
    TableJob(
        "employee-outing",
        "员工外出统计表",
        "考勤分析",
        "员工外出详情",
        "`日期` >= '2026-08-01'",
        20000,
        "近几个月外出明细",
    ),
    TableJob(
        "vehicle-presence",
        "林氏总部在场车辆统计",
        "考勤分析",
        "林氏总部在场车辆统计",
        "`日期` >= '2026-09-01'",
        15000,
        "近两个月车辆在场快照",
    ),
    TableJob(
        "flexible-office",
        "员工弹性办公详情报表",
        "考勤分析",
        "考勤报告-考勤汇总月报表",
        "`月份` IN ('202609','202608','202607')",
        12000,
        "近 3 个月弹性办公汇总",
    ),
    TableJob(
        "employee-makeup-exception",
        "员工补卡异常报表",
        "考勤分析",
        "员工补卡异常详情",
        None,
        15000,
        "补卡异常体量较小，尽量全量抽样上限",
    ),
    TableJob(
        "dealer-lead",
        "经销商引流监管报表",
        "linsy_risk_dealer",
        "store_detail_with_competitor_and_violation",
        None,
        10000,
        "门店引流明细约 5k，可整表",
    ),
    TableJob(
        "dealer-private-outlet",
        "经销商私设网点及导单报表",
        "linsy_risk_dealer",
        "经销商私设网点订单详情",
        None,
        20000,
        "私设网点订单抽样",
    ),
    TableJob(
        "dealer-private-geocode",
        "经销商私设网点（地理缓存）",
        "linsy_risk_dealer",
        "dealer_private_outlet_geocode_cache",
        None,
        5000,
        "地理编码缓存",
    ),
    TableJob(
        "product-margin-agg",
        "产品及渠道毛利（聚合表，联调优先）",
        "linsy_risk_dealer",
        "product_margin_agg",
        None,
        30000,
        "聚合毛利表，比原始明细小",
    ),
    TableJob(
        "product-margin-agg-meta",
        "产品及渠道毛利（聚合元数据）",
        "linsy_risk_dealer",
        "product_margin_agg_meta",
        None,
        100,
        "毛利聚合元数据",
    ),
    TableJob(
        "product-margin-raw",
        "产品及渠道毛利（原始明细抽样）",
        "ls",
        "商品毛利数据源",
        None,
        20000,
        "原始毛利明细抽样，正式跑批仍建议用聚合表",
    ),
    TableJob(
        "product-margin-exclude",
        "产品及渠道毛利（剔除列表）",
        "ls",
        "毛利分析_剔除合并订单列表",
        None,
        5000,
        "毛利剔除名单",
    ),
    TableJob(
        "dealer-aftersale-offline",
        "经销商售后转移（线下已发货抽样）",
        "ls",
        "线下经销采购订单_已发货",
        None,
        15000,
        "线下订单很大，仅抽样",
    ),
    TableJob(
        "dealer-aftersale-online",
        "经销商售后转移（线上退还货抽样）",
        "ls",
        "线上退还货订单_0529",
        None,
        15000,
        "线上退换货抽样",
    ),
    TableJob(
        "purchase-bom-change",
        "采购物料BOM版本变化提示",
        "ods_bi",
        "scm_t_purchase_bom_chang",
        None,
        12000,
        "BOM 变更表约 8k，可接近全量",
    ),
    TableJob(
        "purchase-bom-change-alt",
        "采购物料BOM版本变化（备用表）",
        "ods_bi",
        "purchase_bill_bom_change",
        None,
        8000,
        "备用 BOM 变更表",
    ),
    TableJob(
        "ods-store-dim",
        "门店维度（私设网点关联）",
        "ods_bi",
        "dim_store_basic_info",
        None,
        20000,
        "门店主数据抽样",
    ),
    # 竞品工具偶发依赖
    TableJob(
        "ods-competitor-store",
        "门店竞品工具底表抽样",
        "ods_bi",
        "fact_ofl_shop_cmptv_store_d",
        None,
        20000,
        "竞品门店事实表抽样",
    ),
]


def connect(host: str, user: str, password: str, port: int = 3306) -> Connection:
    return pymysql.connect(
        host=host,
        user=user,
        password=password,
        port=port,
        charset="utf8mb4",
        autocommit=False,
        cursorclass=pymysql.cursors.Cursor,
        connect_timeout=30,
        read_timeout=600,
        write_timeout=600,
    )


def ensure_schema(dst: Connection, schema: str) -> None:
    with dst.cursor() as cur:
        cur.execute(
            f"CREATE DATABASE IF NOT EXISTS `{schema}` "
            "DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci"
        )
    dst.commit()


def fetch_create_table(src: Connection, schema: str, table: str) -> str:
    with src.cursor() as cur:
        cur.execute(f"SHOW CREATE TABLE `{schema}`.`{table}`")
        row = cur.fetchone()
        if not row:
            raise RuntimeError(f"源表不存在: {schema}.{table}")
        return row[1]


def table_exists(conn: Connection, schema: str, table: str) -> bool:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT 1 FROM information_schema.tables "
            "WHERE table_schema=%s AND table_name=%s AND table_type='BASE TABLE' LIMIT 1",
            (schema, table),
        )
        return cur.fetchone() is not None


def count_rows(conn: Connection, schema: str, table: str) -> int:
    with conn.cursor() as cur:
        cur.execute(f"SELECT COUNT(*) FROM `{schema}`.`{table}`")
        return int(cur.fetchone()[0])


def recreate_table(dst: Connection, schema: str, table: str, create_sql: str) -> None:
    ensure_schema(dst, schema)
    with dst.cursor() as cur:
        cur.execute(f"DROP TABLE IF EXISTS `{schema}`.`{table}`")
        # SHOW CREATE TABLE 已含 CREATE TABLE `name`
        # 若含库名限定则极少见；统一在当前连接下执行，并切库
        cur.execute(f"USE `{schema}`")
        cur.execute(create_sql)
    dst.commit()


def copy_sample(
    src: Connection,
    dst: Connection,
    schema: str,
    table: str,
    where: str | None,
    limit: int,
    batch_size: int = 500,
) -> int:
    where_sql = f"WHERE {where}" if where else ""
    select_sql = f"SELECT * FROM `{schema}`.`{table}` {where_sql} LIMIT %s"
    with src.cursor() as scur:
        scur.execute(select_sql, (limit,))
        columns = [col[0] for col in scur.description]
        placeholders = ", ".join(["%s"] * len(columns))
        col_list = ", ".join(f"`{c}`" for c in columns)
        insert_sql = f"INSERT INTO `{schema}`.`{table}` ({col_list}) VALUES ({placeholders})"
        total = 0
        with dst.cursor() as dcur:
            dcur.execute(f"USE `{schema}`")
            while True:
                rows = scur.fetchmany(batch_size)
                if not rows:
                    break
                dcur.executemany(insert_sql, rows)
                total += len(rows)
                dst.commit()
        return total


def run_job(src: Connection, dst: Connection, job: TableJob, *, dry_run: bool) -> dict[str, Any]:
    if not table_exists(src, job.schema, job.table):
        return {"key": job.key, "status": "skip", "reason": "源表不存在"}

    src_count = count_rows(src, job.schema, job.table)
    create_sql = fetch_create_table(src, job.schema, job.table)
    if dry_run:
        return {
            "key": job.key,
            "status": "dry-run",
            "schema": job.schema,
            "table": job.table,
            "src_rows": src_count,
            "limit": job.limit,
            "where": job.where,
            "note": job.note,
        }

    recreate_table(dst, job.schema, job.table, create_sql)
    copied = copy_sample(src, dst, job.schema, job.table, job.where, job.limit)
    dst_count = count_rows(dst, job.schema, job.table)
    return {
        "key": job.key,
        "status": "ok",
        "schema": job.schema,
        "table": job.table,
        "src_rows": src_count,
        "copied": copied,
        "dst_rows": dst_count,
        "note": job.note,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="抽样迁移报表底表到本机 MySQL")
    parser.add_argument("--dry-run", action="store_true", help="只探测源表，不写入本机")
    parser.add_argument(
        "--only",
        default="",
        help="仅迁移指定 key，逗号分隔（如 employee-attendance,purchase-bom-change）",
    )
    parser.add_argument(
        "--skip-existing-nonempty",
        action="store_true",
        help="本机目标表已有数据则跳过（默认覆盖重建）",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    src_host = os.getenv("SRC_HOST", "")
    src_user = os.getenv("SRC_USER", "root")
    src_password = os.getenv("SRC_PASSWORD", os.getenv("MYSQL_PASSWORD", ""))
    dst_host = os.getenv("DST_HOST", "127.0.0.1")
    dst_user = os.getenv("DST_USER", "root")
    dst_password = os.getenv("DST_PASSWORD", os.getenv("MYSQL_PASSWORD", ""))
    if not src_host or not src_password or not dst_password:
        print("请设置 SRC_HOST、SRC_PASSWORD 和 DST_PASSWORD 环境变量", file=sys.stderr)
        return 2

    only = {item.strip() for item in args.only.split(",") if item.strip()}
    jobs = [job for job in JOBS if not only or job.key in only]
    if only:
        unknown = only - {job.key for job in JOBS}
        if unknown:
            print(f"未知 key: {', '.join(sorted(unknown))}", file=sys.stderr)
            print("可选:", ", ".join(job.key for job in JOBS), file=sys.stderr)
            return 2

    print(f"源: {src_user}@{src_host}  →  目标: {dst_user}@{dst_host}")
    print(f"任务数: {len(jobs)}{'（dry-run）' if args.dry_run else ''}")

    src = connect(src_host, src_user, src_password)
    dst = connect(dst_host, dst_user, dst_password)
    results = []
    try:
        for job in jobs:
            print(f"\n→ [{job.key}] {job.report}\n  {job.schema}.{job.table}  ({job.note})")
            if args.skip_existing_nonempty and not args.dry_run:
                if table_exists(dst, job.schema, job.table) and count_rows(dst, job.schema, job.table) > 0:
                    msg = {"key": job.key, "status": "skip", "reason": "本机已有数据"}
                    results.append(msg)
                    print(f"  跳过：本机已有数据")
                    continue
            try:
                result = run_job(src, dst, job, dry_run=args.dry_run)
            except Exception as exc:  # noqa: BLE001
                result = {"key": job.key, "status": "error", "error": str(exc)}
                print(f"  失败: {exc}")
            else:
                if result["status"] == "ok":
                    print(
                        f"  完成: 源 {result['src_rows']} 行 → 复制 {result['copied']} 行 "
                        f"（本机 {result['dst_rows']}）"
                    )
                elif result["status"] == "dry-run":
                    print(
                        f"  探测: 源 {result['src_rows']} 行, limit={result['limit']}, "
                        f"where={result['where'] or '(none)'}"
                    )
                else:
                    print(f"  {result}")
            results.append(result)
    finally:
        src.close()
        dst.close()

    ok = sum(1 for item in results if item.get("status") in {"ok", "dry-run", "skip"})
    err = sum(1 for item in results if item.get("status") == "error")
    print(f"\n汇总: 成功/跳过 {ok}, 失败 {err}, 合计 {len(results)}")
    return 1 if err else 0


if __name__ == "__main__":
    raise SystemExit(main())
