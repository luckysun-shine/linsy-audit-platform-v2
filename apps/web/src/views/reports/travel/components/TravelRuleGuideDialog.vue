<template>
  <el-dialog
    :model-value="modelValue"
    title="异常规则说明"
    width="880px"
    top="6vh"
    class="rule-guide-dialog"
    append-to-body
    @close="emit('update:modelValue', false)"
  >
    <div class="rg-toolbar">
      <div class="rg-tabs">
        <button
          v-for="g in RULE_GUIDE"
          :key="g.category"
          type="button"
          :class="[`cat-${g.category}`, { active: activeCategory === g.category }]"
          @click="activeCategory = g.category"
        >
          {{ g.label }}<em>{{ g.rules.length }}</em>
        </button>
      </div>
      <el-input v-model="keyword" size="small" clearable placeholder="搜索规则码、名称或条件" style="width: 220px">
        <template #prefix><el-icon><Search /></el-icon></template>
      </el-input>
    </div>

    <p class="rg-intro">{{ currentGroup.intro }}</p>

    <div class="rg-list">
      <el-empty v-if="!visibleRules.length" :image-size="60" description="没有匹配的规则" />
      <article
        v-for="r in visibleRules"
        :key="r.code"
        class="rg-card"
        :class="[`cat-${currentGroup.category}`, { focus: r.code === focusCode }]"
      >
        <header>
          <span class="code">{{ r.code }}</span>
          <h4>{{ r.name }}</h4>
          <el-tag :type="riskTagType(r.risk)" size="small" effect="light">{{ r.risk }}风险</el-tag>
          <span class="count">
            当前范围 <b>{{ countOf(r.code) ?? '—' }}</b> 条
          </span>
          <el-button
            size="small"
            type="primary"
            plain
            :disabled="countOf(r.code) === 0"
            @click="emit('drill', r.code)"
          >查看该规则异常</el-button>
        </header>
        <p class="meaning">{{ r.meaning }}</p>
        <div class="rg-section">
          <span class="rg-label">命中条件</span>
          <ul><li v-for="(c, i) in r.conditions" :key="i">{{ c }}</li></ul>
        </div>
        <div v-if="r.excludes?.length" class="rg-section">
          <span class="rg-label">排除情形</span>
          <ul><li v-for="(c, i) in r.excludes" :key="i">{{ c }}</li></ul>
        </div>
        <div v-if="r.tips" class="rg-tip">复核要点：{{ r.tips }}</div>
      </article>
    </div>

    <template #footer>
      <div class="rg-footer">
        <span>口径来源：《差旅合规监管逻辑方案》v5.1；阈值、词表以跑批配置为准。</span>
        <el-button @click="emit('update:modelValue', false)">关闭</el-button>
      </div>
    </template>
  </el-dialog>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { Search } from '@element-plus/icons-vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  rules: { type: Array, default: () => [] },
  category: { type: String, default: '' },
  focusCode: { type: String, default: '' }
})
const emit = defineEmits(['update:modelValue', 'drill'])

const RULE_GUIDE = [
  {
    category: 'share',
    label: '酒店合住',
    intro: '针对已确认同行的同性别人员，按「应订房间数」与「实际占房数」比对，识别同酒店超订和同城分住。连续且成员相同的异常夜合并为一个事件。',
    rules: [
      {
        code: 'A',
        name: '合住超订（强证据同行）',
        risk: '高',
        meaning: '同行关系由申请单互列同行人等强证据确认，入住同一家酒店，但实际占用房间数多于按人数、性别应订的房间数。',
        conditions: [
          '同行来源为 A 类（申请单互列同行 / 报备确认同行合住）',
          '同城同夜入住的主酒店数 = 1',
          '实际占房数 > 应订房间数（同性别按 2 人 1 间折算）'
        ],
        excludes: ['异性同行不纳入合住计算', '已报备「同行不同住」并经确认的情形'],
        tips: '核对每晚明细中的应订 / 实订房间数，以及是否存在临时加入的同行人。'
      },
      {
        code: 'B',
        name: '互证超订（交通互证同行）',
        risk: '中',
        meaning: '申请单未互列同行，但通过同班次机票 / 火车、同部门同性别等交通证据推定同行，入住同一家酒店且超订房间。',
        conditions: [
          '同行来源为 B 类（同班次互证，或同申请单多人未互列）',
          '同城同夜入住的主酒店数 = 1',
          '实际占房数 > 应订房间数'
        ],
        excludes: ['同班次但不同部门、不同目的地的偶遇乘客'],
        tips: '推定同行的可靠度低于 A，需结合申请事由确认是否确为同一出差任务。'
      },
      {
        code: 'C',
        name: '同城分住',
        risk: '中',
        meaning: '已确认同行的人员在同一城市、同一晚分别入住两家及以上酒店，未按合住标准安排住宿。',
        conditions: ['已确认同行（A 或 B 来源）', '同城同夜', '主酒店数 ≥ 2，且有房人数 ≥ 2'],
        excludes: ['因工作地点不同经报备分住的情形'],
        tips: '查看各自酒店与工作地点距离，判断分住是否有合理理由。'
      }
    ]
  },
  {
    category: 'other',
    label: '预定异常',
    intro: '针对酒店订单本身的异常：重复预定、申请单失效后订单仍有效、无申请挂单，以及电竞类酒店入住。',
    rules: [
      {
        code: 'D1',
        name: '重复预定',
        risk: '中',
        meaning: '同一员工两笔有效酒店订单的入住区间相互重叠，存在一人多订、闲置房费嫌疑。',
        conditions: [
          '同一工号的两笔订单，按「入住日 ~ 有效离店日」做区间比较',
          '有效离店日 = 入住日 + 日历夜 − 已退日历夜（扣除退订间夜）',
          '扣除退订后区间仍重叠才报出'
        ],
        excludes: ['工号为空的订单不参与互撞比较', '已全额退订的订单'],
        tips: '核对两笔订单的城市、酒店是否不同，以及是否为他人代订。'
      },
      {
        code: 'D7',
        name: '申请单状态异常挂单',
        risk: '高',
        meaning: '已产生有效酒店订单，但关联的差旅申请单之后被撤销、打回暂存、作废或驳回，订单却仍然有效。',
        conditions: [
          '酒店订单有效（非取消）',
          '能关联到申请单号',
          '申请单当前状态属于异常集合（暂存 / 撤销 / 作废 / 驳回等）'
        ],
        excludes: ['申请单状态为审核通过、关闭、已提交等正常办结状态'],
        tips: '优先催办退订或补办申请，并核实是否已实际入住。'
      },
      {
        code: 'D7X',
        name: '无申请挂单',
        risk: '中',
        meaning: '有效酒店订单完全找不到对应的差旅申请单号。',
        conditions: ['酒店订单有效', '订单上无申请单号，或单号在申请表中不存在'],
        excludes: [],
        tips: '目前为观察规则，需确认是否为系统漏填单号。'
      },
      {
        code: 'D8',
        name: '电竞酒店入住',
        risk: '中',
        meaning: '入住的酒店名称或房型命中电竞类关键词，偏离正常差旅住宿标准。',
        conditions: [
          '酒店订单有效',
          '酒店名称或房型命中词表：电竞、开黑、电玩、网咖、网吧、游戏酒店等'
        ],
        excludes: [],
        tips: '可与合住规则同时命中；关注同一人反复入住电竞酒店的情况。'
      }
    ]
  },
  {
    category: 'duty',
    label: '差旅履职',
    intro: '结合差旅申请、机票火车、考勤打卡与企业用车流水，识别出发 / 返程未按时履职、上班时段用车去娱乐场所、凌晨用车、固定酒店高频预定和频繁出入非公司地址等行为。',
    rules: [
      {
        code: 'F1',
        name: '出发履职（广佛迟发未打卡）',
        risk: '中',
        meaning: '申请写明当日上午已开始出差，但实际很晚才从广州 / 佛山出发，且出发日未在公司打卡。',
        conditions: [
          '申请开始时间早于 10:00',
          '存在从广州 / 佛山出发的有效交通',
          '火车出发时刻 ≥ 12:00，或飞机起飞时刻 ≥ 14:00',
          '出发日无有效上班打卡'
        ],
        excludes: ['当日另有更早的有效交通', '改签后实际早发（以改签后时刻为准）', '出发日为休息或已请假'],
        tips: '核对改签记录与排班，避免休息日误报。'
      },
      {
        code: 'F2',
        name: '返程履职（早到未打卡）',
        risk: '中',
        meaning: '差旅结束日中午前已回到广州 / 佛山，具备回公司上班条件，但当日无上班打卡。',
        conditions: [
          '以申请结束日期为考察日',
          '返程交通到达广州 / 佛山的时刻早于 12:00',
          '考察日无有效上班打卡（默认打卡窗口 06:00–14:00）'
        ],
        excludes: ['当日为休息或请假', '抵达后报备当日继续市外出差'],
        tips: '火车到达时刻常缺失，定责以机票为主。'
      },
      {
        code: 'F3',
        name: '用车场所（上班时段涉娱乐）',
        risk: '高',
        meaning: '工作时间内使用公司用车，上车点或下车点涉及娱乐休闲场所，偏离履职。',
        conditions: [
          '用车订单有效且费用归属公司',
          '用车时刻在上班时段（默认工作日 09:00–18:00）',
          '上车 / 下车地址、POI、商户名任一命中娱乐词表：KTV、酒吧、足浴、足疗、洗浴、棋牌、麻将、剧本杀、密室等',
          '公园、景区、游乐园、海洋馆等命中时降为中风险'
        ],
        excludes: ['客户拜访白名单地址', '节假日', '起终点均为「林氏家居」公务点的误伤'],
        tips: '详情中「命中端」标明是上车、下车还是两端命中。'
      },
      {
        code: 'F4',
        name: '用车时段（凌晨用车）',
        risk: '中',
        meaning: '凌晨时段使用公司用车，提示异常出行或娱乐后返回。',
        conditions: ['用车开始时刻在 01:00–05:00 之间', '30 天内同一人 ≥ 3 次，或同时命中 F3 时升为高风险'],
        excludes: ['机场 / 高铁站接驳且有临近航班车次', '夜间生产值班白名单部门'],
        tips: '关注 30 日频次与上下车地点。'
      },
      {
        code: 'F5',
        name: '酒店偏好（固定酒店高频预定）',
        risk: '中',
        meaning: '个人反复预订同一家酒店，偏离出差地随机入住的常态，存在与酒店串通套取差旅费的嫌疑。',
        conditions: [
          '统计窗口默认滚动 12 个月',
          '同人同酒店有效订单 ≥ 5 笔；或间夜占比 ≥ 40% 且订单 ≥ 3 笔；或金额占比 ≥ 40% 且金额 ≥ 5000 元'
        ],
        excludes: ['公司协议酒店', '长期派驻并已报备', '目的地酒店供给极少'],
        tips: '协议外酒店、电竞或民宿类，或与 F1 / F2 叠加时加重。'
      },
      {
        code: 'F6',
        name: '用车轨迹（频繁出入非公司地址）',
        risk: '中',
        meaning: '打车起终点反复落在与公司无关的地址，疑似用公司用车处理个人事务。',
        conditions: [
          '上下车地址均不含「林氏家居」（初期公务地址识别口径）',
          '同一非公务地址簇 30 天内出现 ≥ 5 次',
          '默认聚焦基地城市（广州 / 佛山）内的用车'
        ],
        excludes: ['出差在外地且下车点在出差目的地城市', '加班夜间回宿舍点'],
        tips: '上下车命中娱乐词时优先归入 F3，F6 侧重非公务、非娱乐的重复地址。'
      }
    ]
  }
]

const activeCategory = ref('share')
const keyword = ref('')

const currentGroup = computed(() => RULE_GUIDE.find((g) => g.category === activeCategory.value) || RULE_GUIDE[0])

const visibleRules = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  if (!kw) return currentGroup.value.rules
  return currentGroup.value.rules.filter((r) =>
    [r.code, r.name, r.meaning, ...r.conditions, ...(r.excludes || [])].join(' ').toLowerCase().includes(kw)
  )
})

const countMap = computed(() => Object.fromEntries(props.rules.map((r) => [r.ruleCode, r.count || 0])))
const countOf = (code) => countMap.value[code] ?? null
const riskTagType = (risk) => (risk === '高' ? 'danger' : 'warning')

const categoryOf = (code) => RULE_GUIDE.find((g) => g.rules.some((r) => r.code === code))?.category

watch(
  () => props.modelValue,
  (visible) => {
    if (!visible) return
    keyword.value = ''
    activeCategory.value = categoryOf(props.focusCode) || props.category || 'share'
  }
)

watch(keyword, (kw) => {
  const value = kw.trim().toLowerCase()
  if (!value || visibleRules.value.length) return
  const hit = RULE_GUIDE.find((g) =>
    g.rules.some((r) => [r.code, r.name, r.meaning, ...r.conditions].join(' ').toLowerCase().includes(value))
  )
  if (hit) activeCategory.value = hit.category
})
</script>

<style lang="scss" scoped>
$share: #722ed1;
$other: #13c2c2;
$duty: #fa8c16;

.rg-toolbar { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.rg-tabs { display: inline-flex; background: #f2f3f5; border-radius: 8px; padding: 3px;
  button { border: 0; background: transparent; padding: 6px 16px; border-radius: 6px; font-size: 13px; color: #4e5969; cursor: pointer;
    em { font-style: normal; margin-left: 6px; font-size: 12px; color: #8f959e; }
    &.active { background: #1890ff; color: #fff; font-weight: 600; em { color: rgba(255, 255, 255, 0.8); } }
  }
}
.rg-intro { margin: 12px 0; padding: 10px 12px; background: #f0f7ff; border-radius: 6px; font-size: 13px; color: #4e5969; line-height: 1.6; }
.rg-list { max-height: 60vh; overflow-y: auto; padding-right: 4px; display: flex; flex-direction: column; gap: 12px; }
.rg-card { border: 1px solid #ebedf0; border-left: 4px solid #1890ff; border-radius: 8px; padding: 12px 14px;
  &.cat-share { border-left-color: $share; .code { background: $share; } }
  &.cat-other { border-left-color: $other; .code { background: $other; } }
  &.cat-duty { border-left-color: $duty; .code { background: $duty; } }
  &.focus { box-shadow: 0 0 0 2px #91caff; }
  header { display: flex; align-items: center; gap: 8px; flex-wrap: wrap;
    .code { color: #fff; font-weight: 700; font-size: 12px; border-radius: 4px; padding: 0 6px; line-height: 22px; min-width: 28px; text-align: center; }
    h4 { margin: 0; font-size: 15px; color: #262626; }
    .count { margin-left: auto; font-size: 12px; color: #8f959e; b { color: #1890ff; font-size: 14px; } }
  }
  .meaning { margin: 8px 0; font-size: 13px; color: #303133; line-height: 1.6; }
}
.rg-section { display: grid; grid-template-columns: 64px minmax(0, 1fr); gap: 8px; font-size: 13px; margin-top: 6px;
  .rg-label { color: #8f959e; padding-top: 1px; }
  ul { margin: 0; padding-left: 16px; color: #4e5969; line-height: 1.7; }
}
.rg-tip { margin-top: 8px; font-size: 12px; color: #ad6800; background: #fffbe6; border-radius: 4px; padding: 6px 10px; }
.rg-footer { display: flex; align-items: center; justify-content: space-between; font-size: 12px; color: #8f959e; }
</style>
