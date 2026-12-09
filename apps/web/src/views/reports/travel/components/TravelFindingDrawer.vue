<template>
  <el-drawer
    :model-value="modelValue"
    size="720px"
    :with-header="false"
    @close="handleClose"
  >
    <div v-loading="loading" class="finding-drawer">
      <header class="fd-head">
        <div class="fd-nav">
          <el-button v-if="history.length" size="small" text @click="goBack">
            <el-icon><ArrowLeft /></el-icon>返回上一条
          </el-button>
          <span class="fd-id">{{ currentId }}</span>
          <el-button class="fd-close" size="small" text @click="handleClose">
            <el-icon><Close /></el-icon>
          </el-button>
        </div>
        <template v-if="finding">
          <div class="fd-title">
            <span class="rule-code" :class="`cat-${finding.category}`">{{ finding.ruleCode }}</span>
            <h3>{{ finding.ruleName }}</h3>
            <el-tag :type="finding.riskLevel === '高' ? 'danger' : 'warning'" effect="dark" size="small">
              {{ finding.riskLevel || '-' }}风险
            </el-tag>
            <el-tag size="small" effect="plain">{{ categoryLabel(finding.category) }}</el-tag>
          </div>
          <div class="fd-sub">
            <span>{{ finding.eventDate || '-' }}<template v-if="finding.eventEnd"> ~ {{ finding.eventEnd }}</template></span>
            <span class="dot">·</span>
            <el-link
              v-if="finding.empK && finding.category !== 'share'"
              type="primary"
              :underline="false"
              @click="emit('open-employee', finding.empK)"
            >{{ finding.empName || finding.empK }}</el-link>
            <span v-else>{{ finding.empName || '-' }}</span>
            <span class="dot">·</span>
            <span>{{ finding.deptName }}</span>
          </div>
        </template>
      </header>

      <template v-if="detail && finding">
        <section class="fd-block judge">
          <div class="label">判定说明</div>
          <p>{{ finding.remark || '—' }}</p>
          <div v-if="finding.metric || finding.keyword" class="judge-tags">
            <el-tag v-if="finding.metric" size="small" type="info">{{ finding.metric }}</el-tag>
            <el-tag v-if="finding.keyword" size="small" type="danger" effect="plain">命中：{{ finding.keyword }}</el-tag>
            <el-tag v-if="finding.linkStrength" size="small" effect="plain">关联：{{ finding.linkStrength }}</el-tag>
          </div>
        </section>

        <!-- 履职 -->
        <template v-if="finding.category === 'duty'">
          <section class="fd-block">
            <div class="label">行为信息</div>
            <div class="kv-grid">
              <span class="k">事件时刻</span><span class="v">{{ raw.event_time || raw.event_date || '-' }}</span>
              <span class="k">方式</span><span class="v">{{ raw.transport_mode || '-' }}</span>
              <span class="k">出发/上车</span><span class="v wide">{{ raw.from_place || '-' }}</span>
              <span class="k">到达/下车</span><span class="v wide">{{ raw.to_place || '-' }}</span>
              <span class="k">命中端</span><span class="v">{{ raw.hit_side || '-' }}</span>
              <span class="k">30日频次</span><span class="v">{{ raw.freq_30d ?? '-' }}</span>
              <span class="k">金额</span><span class="v wide">{{ fmtAmount(raw.amount) }}</span>
              <span class="k">订单号<em v-if="orderNos.length > 1">{{ orderNos.length }}</em></span>
              <span class="v wide">
                <template v-if="orderNos.length">
                  <span v-for="no in visibleOrderNos" :key="no" class="no-chip">{{ no }}</span>
                  <el-button v-if="orderNos.length > ORDER_PREVIEW" link type="primary" size="small" @click="orderExpanded = !orderExpanded">
                    {{ orderExpanded ? '收起' : `展开全部 ${orderNos.length} 单` }}
                  </el-button>
                </template>
                <template v-else>-</template>
              </span>
            </div>
          </section>
          <section class="fd-block">
            <div class="label">证据链（{{ detail.evidence?.length || 0 }}）</div>
            <el-empty v-if="!detail.evidence?.length" :image-size="48" description="无证据行" />
            <el-timeline v-else>
              <el-timeline-item
                v-for="ev in detail.evidence"
                :key="ev.evidence_seq"
                :timestamp="ev.evidence_time || ''"
                placement="top"
              >
                <el-tag size="small" effect="plain">{{ evidenceLabel(ev.evidence_type) }}</el-tag>
                <el-tooltip v-if="splitNos(ev.ref_id).length > 1" placement="top" popper-class="tc-ref-popper">
                  <template #content>{{ splitNos(ev.ref_id).join('\n') }}</template>
                  <span class="ev-ref more">{{ splitNos(ev.ref_id)[0] }} 等 {{ splitNos(ev.ref_id).length }} 单</span>
                </el-tooltip>
                <span v-else class="ev-ref">{{ ev.ref_id }}</span>
                <p class="ev-text">{{ ev.evidence_txt }}</p>
              </el-timeline-item>
            </el-timeline>
          </section>
        </template>

        <!-- 合住 -->
        <template v-if="finding.category === 'share'">
          <section class="fd-block">
            <div class="label">合住核算</div>
            <div class="stat-grid">
              <div><span>应同住</span><b>{{ raw.share_cnt ?? '-' }}人</b></div>
              <div><span>应订房</span><b>{{ raw.expect_rooms ?? '-' }}间</b></div>
              <div><span>实订房</span><b class="danger">{{ raw.actual_rooms ?? '-' }}间</b></div>
              <div><span>超订</span><b class="danger">{{ raw.extra_rooms ?? '-' }}间</b></div>
              <div><span>异常夜数</span><b>{{ raw.episode_nights ?? '-' }}</b></div>
              <div><span>分摊金额</span><b>{{ fmtAmount(raw.amount_alloc) }}</b></div>
            </div>
            <p v-if="raw.report_summary" class="muted">报备：{{ raw.report_summary }}</p>
          </section>
          <section class="fd-block">
            <div class="label">每晚明细（{{ detail.nights?.length || 0 }}）</div>
            <el-table :data="detail.nights || []" size="small" border max-height="220">
              <el-table-column prop="stay_night" label="日期" width="105" />
              <el-table-column prop="hotel_names" label="酒店" min-width="160" show-overflow-tooltip />
              <el-table-column prop="share_cnt" label="应同住" width="70" />
              <el-table-column prop="expect_rooms" label="应订" width="60" />
              <el-table-column prop="actual_rooms" label="实订" width="60" />
            </el-table>
          </section>
          <section class="fd-block">
            <div class="label">涉及成员（{{ detail.members?.length || 0 }}）</div>
            <div class="member-list">
              <el-tag
                v-for="m in detail.members || []"
                :key="m.emp_k"
                :type="m.in_present ? 'primary' : 'info'"
                effect="plain"
                class="member-tag"
                @click="emit('open-employee', m.emp_k)"
              >
                {{ m.emp_name }}<span class="muted-inline">{{ m.sex ? ` · ${m.sex}` : '' }}{{ m.in_present ? ' · 在场' : '' }}</span>
              </el-tag>
            </div>
          </section>
        </template>

        <section v-if="detail.orders?.length" class="fd-block">
          <div class="label">关联酒店订单（{{ detail.orders.length }}）</div>
          <el-table :data="detail.orders" size="small" border max-height="240">
            <el-table-column prop="order_no" label="订单号" width="140" show-overflow-tooltip />
            <el-table-column prop="guest_name" label="入住人" width="90" show-overflow-tooltip />
            <el-table-column prop="hotel_name" label="酒店" min-width="150" show-overflow-tooltip />
            <el-table-column prop="room_type" label="房型" width="100" show-overflow-tooltip />
            <el-table-column prop="check_in" label="入住" width="100" />
            <el-table-column label="金额" width="90">
              <template #default="{ row }">{{ fmtAmount(row.amount) }}</template>
            </el-table-column>
          </el-table>
        </section>

        <section class="fd-block">
          <div class="label">关联行程（{{ detail.trips?.length || 0 }}）</div>
          <el-empty v-if="!detail.trips?.length" :image-size="48" description="未关联到申请单行程" />
          <div v-for="t in detail.trips || []" :key="t.apply_no" class="trip-row">
            <div>
              <b>{{ t.apply_no }}</b>
              <span class="muted-inline">{{ t.applicant_name }} · {{ (t.start_time || '').slice(0, 10) }} ~ {{ (t.end_time || '').slice(0, 10) }} · {{ t.dest_list || '' }}</span>
            </div>
            <div class="trip-actions">
              <el-button size="small" link type="primary" @click="emit('open-trip', t.apply_no)">行程详情</el-button>
              <el-button size="small" link @click="emit('open-ledger', t.apply_no)">在台账查看</el-button>
            </div>
          </div>
        </section>

        <section class="fd-block">
          <div class="label">同人其他异常（{{ detail.related?.length || 0 }}）</div>
          <el-empty v-if="!detail.related?.length" :image-size="48" description="无其他异常" />
          <el-table
            v-else
            :data="detail.related"
            size="small"
            max-height="260"
            class="clickable-table"
            @row-click="(row) => openRelated(row.findingId)"
          >
            <el-table-column prop="eventDate" label="日期" width="100" />
            <el-table-column label="规则" width="130">
              <template #default="{ row }">{{ row.ruleCode }} {{ row.ruleName }}</template>
            </el-table-column>
            <el-table-column prop="riskLevel" label="风险" width="60" />
            <el-table-column prop="place" label="地点/对象" min-width="160" show-overflow-tooltip />
          </el-table>
        </section>
      </template>
      <el-empty v-else-if="!loading && errorText" :description="errorText" />
    </div>
  </el-drawer>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { ArrowLeft, Close } from '@element-plus/icons-vue'
import { getTravelComplianceFinding } from '@/api/travelCompliance'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  findingId: { type: String, default: '' }
})
const emit = defineEmits(['update:modelValue', 'open-employee', 'open-trip', 'open-ledger'])

const loading = ref(false)
const detail = ref(null)
const errorText = ref('')
const currentId = ref('')
const history = ref([])
let requestSeq = 0

const finding = computed(() => detail.value?.finding || null)
const raw = computed(() => detail.value?.raw || {})

const ORDER_PREVIEW = 4
const orderExpanded = ref(false)
const splitNos = (v) => String(v || '').split(/[,，\s]+/).filter(Boolean)
const orderNos = computed(() => splitNos(raw.value.order_no))
const visibleOrderNos = computed(() => (orderExpanded.value ? orderNos.value : orderNos.value.slice(0, ORDER_PREVIEW)))

const CATEGORY = { share: '酒店合住', other: '预定异常', duty: '差旅履职' }
const EVIDENCE = { punch: '打卡', air: '机票', train: '火车', taxi: '用车', hotel: '酒店', apply: '申请单' }
const categoryLabel = (c) => CATEGORY[c] || c
const evidenceLabel = (t) => EVIDENCE[t] || t || '证据'
const fmtAmount = (v) => (v === null || v === undefined || v === '' ? '-' : `¥${Number(v).toLocaleString()}`)

const load = async (id) => {
  if (!id) return
  const seq = ++requestSeq
  currentId.value = id
  orderExpanded.value = false
  loading.value = true
  errorText.value = ''
  try {
    const res = await getTravelComplianceFinding(id)
    if (seq !== requestSeq) return
    if ((res.code === 'OK' || res.code === 200)) {
      detail.value = res.data
    } else {
      detail.value = null
      errorText.value = res.message || '加载失败'
    }
  } catch (e) {
    if (seq !== requestSeq) return
    detail.value = null
    errorText.value = e?.response?.data?.message || e.message || '加载失败'
  } finally {
    if (seq === requestSeq) loading.value = false
  }
}

const openRelated = (id) => {
  if (!id || id === currentId.value) return
  history.value.push(currentId.value)
  load(id)
}

const goBack = () => {
  const prev = history.value.pop()
  if (prev) load(prev)
}

const handleClose = () => emit('update:modelValue', false)

watch(
  () => [props.modelValue, props.findingId],
  ([visible, id]) => {
    if (visible && id) {
      history.value = []
      load(id)
    }
  },
  { immediate: true }
)
</script>

<style lang="scss" scoped>
.finding-drawer { padding: 4px 4px 32px; min-height: 300px; }
.fd-head { position: sticky; top: -20px; z-index: 2; background: #fff; padding: 4px 0 12px; border-bottom: 1px solid #f0f2f5; margin-bottom: 16px; }
.fd-nav { display: flex; align-items: center; gap: 8px; margin-bottom: 8px;
  .fd-id { font-size: 12px; color: #909399; font-family: Menlo, monospace; }
  .fd-close { margin-left: auto; }
}
.fd-title { display: flex; align-items: center; gap: 10px;
  h3 { margin: 0; font-size: 18px; font-weight: 600; color: #262626; }
}
.rule-code { display: inline-flex; align-items: center; justify-content: center; min-width: 36px; height: 26px; padding: 0 6px; border-radius: 6px; font-weight: 700; font-size: 13px; color: #fff;
  &.cat-share { background: #722ed1; }
  &.cat-other { background: #13c2c2; }
  &.cat-duty { background: #fa8c16; }
}
.kv-grid { display: grid; grid-template-columns: 84px minmax(0, 1fr) 84px minmax(0, 1fr); border: 1px solid #ebeef5; border-radius: 6px; overflow: hidden; font-size: 13px;
  .k, .v { padding: 8px 10px; border-bottom: 1px solid #ebeef5; line-height: 1.5; }
  .k { background: #f5f7fa; color: #606266; white-space: nowrap; display: flex; align-items: flex-start; gap: 4px;
    em { font-style: normal; font-size: 11px; color: #fff; background: #1890ff; border-radius: 8px; padding: 0 5px; line-height: 16px; margin-top: 2px; }
  }
  .v { color: #303133; word-break: break-all; overflow-wrap: anywhere; min-width: 0; }
  .v.wide { grid-column: span 3; }
  > :nth-last-child(-n + 2) { border-bottom: 0; }
}
.no-chip { display: inline-block; font-family: Menlo, monospace; font-size: 12px; background: #f0f5ff; color: #1d39c4; border-radius: 4px; padding: 1px 6px; margin: 0 6px 4px 0; }
.fd-sub { margin-top: 8px; font-size: 13px; color: #606266; display: flex; align-items: center; gap: 6px; flex-wrap: wrap;
  .dot { color: #c0c4cc; }
}
.fd-block { margin-bottom: 20px;
  .label { font-size: 13px; font-weight: 600; color: #303133; margin-bottom: 8px; }
}
.judge { background: #fff7ed; border: 1px solid #fed7aa; border-radius: 8px; padding: 12px 14px;
  p { margin: 0; color: #7c2d12; font-size: 13px; line-height: 1.6; }
  .judge-tags { margin-top: 8px; display: flex; gap: 6px; flex-wrap: wrap; }
}
.stat-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px;
  div { background: #f7f8fa; border-radius: 6px; padding: 8px 10px; display: flex; flex-direction: column; gap: 2px; }
  span { font-size: 12px; color: #909399; }
  b { font-size: 16px; color: #303133; &.danger { color: #dc2626; } }
}
.member-list { display: flex; flex-wrap: wrap; gap: 6px; }
.member-tag { cursor: pointer; }
.muted, .muted-inline { color: #909399; font-size: 12px; }
.muted-inline { margin-left: 6px; }
.ev-ref { margin-left: 6px; font-size: 12px; color: #909399; font-family: Menlo, monospace; word-break: break-all;
  &.more { cursor: help; border-bottom: 1px dashed #c0c4cc; }
}
.ev-text { margin: 4px 0 0; font-size: 13px; color: #303133; line-height: 1.5; word-break: break-all; }
.trip-row { display: flex; justify-content: space-between; align-items: center; gap: 8px; padding: 8px 10px; border: 1px solid #ebeef5; border-radius: 6px; margin-bottom: 6px; font-size: 13px;
  > div:first-child { min-width: 0; word-break: break-all; }
}.trip-actions { flex-shrink: 0; }
.clickable-table :deep(tr) { cursor: pointer; }
</style>

<style lang="scss">
.tc-ref-popper { max-width: 320px; white-space: pre-line; font-family: Menlo, monospace; font-size: 12px; max-height: 260px; overflow-y: auto; }
</style>
