"""Report id → source table mapping (aligned with legacy SJ_Linsy_Risk_System report models)."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class FilterSpec:
    """Map request filter key (and Chinese UI labels) to a DB column."""

    keys: tuple[str, ...]
    column: str
    mode: str = "like"  # like | eq | month | date_from | date_to | gte | lte


@dataclass(frozen=True)
class ReportSource:
    report_id: str
    schema: str
    table: str
    columns: tuple[str, ...]
    filters: tuple[FilterSpec, ...] = field(default_factory=tuple)
    order_by: str = ""
    export_limit: int = 50000
    preview_limit: int = 100


# UI 中文筛选项别名统一进 FilterSpec.keys
REPORT_SOURCES: dict[str, ReportSource] = {
    "employee-attendance": ReportSource(
        report_id="employee-attendance",
        schema="考勤分析",
        table="员工报告-员工月度全面考勤详情",
        columns=(
            "月份", "工号", "姓名", "岗位", "岗位类型", "一级部门", "二级部门", "部门",
            "是否弹性办公人员", "月天数", "休息天数", "应上班天数", "上班天数", "带薪天数",
            "出差天数", "请假总天数", "加班总时数", "异常考勤次数", "旷工天数", "忘记打卡次数",
            "补卡总次数", "迟到次数", "早退次数", "弹性办公分钟数", "外出异常次数",
        ),
        filters=(
            FilterSpec(("month", "统计月份", "月份"), "月份", "month"),
            FilterSpec(("deptLevel1", "一级部门"), "一级部门", "like"),
            FilterSpec(("employeeName", "员工姓名", "姓名"), "姓名", "like"),
            FilterSpec(("employeeNo", "工号"), "工号", "eq"),
            FilterSpec(("department", "部门"), "部门", "like"),
        ),
        order_by="`月份` DESC, `工号` ASC",
    ),
    "employee-outing": ReportSource(
        report_id="employee-outing",
        schema="考勤分析",
        table="员工外出详情",
        columns=(
            "日期", "姓名", "工号", "一级部门", "二级部门", "职位", "班次",
            "出勤时长", "外出时长", "异常外出时长", "外出异常次数",
        ),
        filters=(
            FilterSpec(("startDate", "开始日期"), "日期", "date_from"),
            FilterSpec(("endDate", "结束日期"), "日期", "date_to"),
            FilterSpec(("deptLevel1", "一级部门"), "一级部门", "like"),
            FilterSpec(("employeeName", "员工姓名", "姓名"), "姓名", "like"),
            FilterSpec(("employeeNo", "工号"), "工号", "eq"),
        ),
        order_by="`日期` DESC, `工号` ASC",
    ),
    "vehicle-presence": ReportSource(
        report_id="vehicle-presence",
        schema="考勤分析",
        table="林氏总部在场车辆统计",
        columns=("日期", "检查时间", "在场数量", "9:00-10:30出场数量", "16:00-17:00出场数量", "车辆类型", "班次"),
        filters=(
            FilterSpec(("statDate", "统计日期", "日期"), "日期", "eq"),
            FilterSpec(("startDate", "开始日期"), "日期", "date_from"),
            FilterSpec(("endDate", "结束日期"), "日期", "date_to"),
            FilterSpec(("vehicleType", "车辆类型"), "车辆类型", "eq"),
        ),
        order_by="`日期` DESC, `检查时间` DESC",
    ),
    "flexible-office": ReportSource(
        report_id="flexible-office",
        schema="考勤分析",
        table="考勤报告-考勤汇总月报表",
        columns=(
            "月份", "工号", "姓名", "岗位", "是否弹性办公人员", "上班天数",
            "弹性办公分钟数", "弹性办公超时天数", "应上班天数",
        ),
        filters=(
            FilterSpec(("month", "统计月份", "月份"), "月份", "month"),
            FilterSpec(("employeeName", "员工姓名", "姓名"), "姓名", "like"),
            FilterSpec(("isFlexible", "是否弹性办公人员"), "是否弹性办公人员", "eq"),
        ),
        order_by="`月份` DESC, `工号` ASC",
    ),
    "employee-makeup-exception": ReportSource(
        report_id="employee-makeup-exception",
        schema="考勤分析",
        table="员工补卡异常详情",
        columns=(
            "日期", "工号", "姓名", "岗位", "一级部门", "二级部门", "补卡类型",
            "异常时间", "第一次进入时间", "班次",
        ),
        filters=(
            FilterSpec(("startDate", "开始日期"), "日期", "date_from"),
            FilterSpec(("endDate", "结束日期"), "日期", "date_to"),
            FilterSpec(("deptLevel1", "一级部门"), "一级部门", "like"),
            FilterSpec(("employeeName", "员工姓名", "姓名"), "姓名", "like"),
        ),
        order_by="`日期` DESC, `工号` ASC",
    ),
    "dealer-lead": ReportSource(
        report_id="dealer-lead",
        schema="linsy_risk_dealer",
        table="store_detail_with_competitor_and_violation",
        columns=(
            "统计月份", "实体店编码", "实体店名称", "实体店店态", "省", "市", "区",
            "实控人", "支付业绩", "发货业绩", "话务下推量", "本月成交数量", "本月成交金额",
            "经营竞品", "历史违规汇总",
        ),
        filters=(
            FilterSpec(("month", "统计月份"), "统计月份", "month"),
            FilterSpec(("storeName", "门店名称", "实体店名称"), "实体店名称", "like"),
            FilterSpec(("controller", "经销商", "实控人"), "实控人", "like"),
            FilterSpec(("city", "城市", "市"), "市", "like"),
        ),
        order_by="`统计月份` DESC, `实体店编码` ASC",
    ),
    "dealer-private-outlet": ReportSource(
        report_id="dealer-private-outlet",
        schema="linsy_risk_dealer",
        table="经销商私设网点订单详情",
        columns=(
            "合并订单号", "销售订单", "原始店铺", "实控人", "店铺省", "店铺市",
            "发货时间", "收货省", "收货市", "收货详细地址", "商品编码", "商品名称", "实际售价",
        ),
        filters=(
            FilterSpec(("startDate", "开始日期"), "发货时间", "date_from"),
            FilterSpec(("endDate", "结束日期"), "发货时间", "date_to"),
            FilterSpec(("dealer", "经销商", "实控人"), "实控人", "like"),
            FilterSpec(("store", "原始店铺"), "原始店铺", "like"),
        ),
        order_by="`发货时间` DESC",
        export_limit=30000,
    ),
    "product-margin": ReportSource(
        report_id="product-margin",
        schema="linsy_risk_dealer",
        table="product_margin_agg",
        columns=(
            "scene", "stat_month", "channel_key", "product_code", "product_name",
            "profit_class", "qty", "order_cnt", "price_sum", "cost_sum", "actual_price_sum",
        ),
        filters=(
            FilterSpec(("month", "统计月份"), "stat_month", "month"),
            FilterSpec(("channel", "渠道"), "channel_key", "like"),
            FilterSpec(("productCode", "产品编码"), "product_code", "like"),
            FilterSpec(("scene", "业务口径"), "scene", "eq"),
            FilterSpec(("profitClass", "风险类型", "利润分类"), "profit_class", "like"),
        ),
        order_by="`stat_month` DESC, `product_code` ASC",
        export_limit=30000,
    ),
    "purchase-bom-change": ReportSource(
        report_id="purchase-bom-change",
        schema="ods_bi",
        table="scm_t_purchase_bom_chang",
        columns=(
            "采购订单号", "供应商编码", "供应商名称", "物料编码", "物料名称", "物料分组",
            "物料规格", "采购时间", "采购组名称", "项目组", "单据类型",
            "产品的BOM签价单号", "产品的BOM版本", "上一单采购单", "上一单采购时间", "上一单BOM版本",
        ),
        filters=(
            FilterSpec(("startDate", "开始日期"), "采购时间", "date_from"),
            FilterSpec(("endDate", "结束日期"), "采购时间", "date_to"),
            FilterSpec(("supplier", "供应商", "供应商名称"), "供应商名称", "like"),
            FilterSpec(("materialCode", "物料编码"), "物料编码", "like"),
            FilterSpec(("month", "统计月份"), "采购时间", "month"),
        ),
        order_by="`采购时间` DESC",
    ),
    "dealer-aftersale-transfer": ReportSource(
        report_id="dealer-aftersale-transfer",
        schema="ls",
        table="线下经销采购订单_已发货",
        columns=(
            "合并订单", "销售订单", "原始店铺", "订单店铺", "发货时间", "商品编码", "商品名称",
            "物料编码", "收货人", "收货人电话", "收货省", "收货市", "收货详细地址",
        ),
        filters=(
            FilterSpec(("startDate", "开始日期"), "发货时间", "date_from"),
            FilterSpec(("endDate", "结束日期"), "发货时间", "date_to"),
            FilterSpec(("dealer", "经销商", "原始店铺"), "原始店铺", "like"),
            FilterSpec(("store", "订单店铺"), "订单店铺", "like"),
        ),
        order_by="`发货时间` DESC",
        export_limit=20000,
    ),
}


def get_report_source(report_id: str) -> ReportSource | None:
    return REPORT_SOURCES.get(report_id)
