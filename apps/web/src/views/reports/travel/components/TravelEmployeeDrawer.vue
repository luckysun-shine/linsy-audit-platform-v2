<template>
  <el-drawer
    :model-value="modelValue"
    size="640px"
    title="员工差旅异常画像"
    @close="emit('update:modelValue', false)"
  >
    <div v-loading="loading" class="emp-drawer">
      <template v-if="profile">
        <section class="emp-head">
          <div class="avatar">{{ (profile.employee.empName || '?').slice(-2) }}</div>
          <div>
            <h3>{{ profile.employee.empName || '-' }}<span class="emp-no">{{ profile.employee.empNo }}</span></h3>
            <p>{{ profile.employee.deptName || '未知部门' }}</p>
          </div>
          <div class="emp-stats">
            <div><b>{{ profile.total }}</b><span>异常（全周期）</span></div>
            <div><b class="danger">{{ profile.highCount }}</b><span>高风险</span></div>
            <div><b>{{ profile.rules.length }}</b><span>命中规则</span></div>
          </div>
        </section>

        <section class="block">
          <div class="label">规则分布 <span class="hint">点击筛选下方列表</span></div>
          <div class="rule-tags">
            <el-check-tag
              v-for="r in profile.rules"
              :key="r.ruleCode"
              :checked="activeRule === r.ruleCode"
              @change="activeRule = activeRule === r.ruleCode ? '' : r.ruleCode"
            >
              {{ r.ruleCode }} {{ r.ruleName }} · {{ r.count }}
            </el-check-tag>
          </div>
        </section>

        <section class="block">
          <div class="label">月度分布</div>
          <div class="month-bars">
            <div v-for="m in profile.months" :key="m.month" class="bar-col" :title="`${m.month}：${m.count} 条`">
              <div class="bar" :style="{ height: `${Math.max(6, (m.count / maxMonth) * 64)}px` }" />
              <span>{{ m.month.slice(2) }}</span>
            </div>
          </div>
        </section>

        <section class="block">
          <div class="label">异常记录（{{ filteredFindings.length }}）</div>
          <el-table
            :data="filteredFindings"
            size="small"
            max-height="420"
            class="clickable-table"
            @row-click="(row) => emit('open-finding', row.findingId)"
          >
            <el-table-column prop="eventDate" label="日期" width="100" />
            <el-table-column label="规则" width="130">
              <template #default="{ row }">{{ row.ruleCode }} {{ row.ruleName }}</template>
            </el-table-column>
            <el-table-column label="风险" width="60">
              <template #default="{ row }">
                <span :class="row.riskLevel === '高' ? 'risk-high' : 'risk-mid'">{{ row.riskLevel }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="place" label="地点/对象" min-width="160" show-overflow-tooltip />
          </el-table>
        </section>
      </template>
      <el-empty v-else-if="!loading" :description="errorText || '暂无数据'" />
    </div>
  </el-drawer>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { getTravelComplianceEmployee } from '@/api/travelCompliance'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  empK: { type: String, default: '' }
})
const emit = defineEmits(['update:modelValue', 'open-finding'])

const loading = ref(false)
const profile = ref(null)
const errorText = ref('')
const activeRule = ref('')
let requestSeq = 0

const maxMonth = computed(() => Math.max(1, ...(profile.value?.months || []).map((m) => m.count)))
const filteredFindings = computed(() => {
  const list = profile.value?.findings || []
  return activeRule.value ? list.filter((f) => f.ruleCode === activeRule.value) : list
})

const load = async (id) => {
  const seq = ++requestSeq
  loading.value = true
  errorText.value = ''
  activeRule.value = ''
  try {
    const res = await getTravelComplianceEmployee(id)
    if (seq !== requestSeq) return
    profile.value = (res.code === 'OK' || res.code === 200) ? res.data : null
    if (res.code !== 'OK' && res.code !== 200) errorText.value = res.message
  } catch (e) {
    if (seq !== requestSeq) return
    profile.value = null
    errorText.value = e?.response?.data?.message || e.message || '加载失败'
  } finally {
    if (seq === requestSeq) loading.value = false
  }
}

watch(
  () => [props.modelValue, props.empK],
  ([visible, id]) => {
    if (visible && id) load(id)
  },
  { immediate: true }
)
</script>

<style lang="scss" scoped>
.emp-drawer { padding: 0 4px 24px; min-height: 240px; }
.emp-head { display: flex; align-items: center; gap: 14px; padding: 14px; background: #f7f8fa; border-radius: 10px; margin-bottom: 18px;
  .avatar { width: 48px; height: 48px; border-radius: 50%; background: linear-gradient(135deg, #1890ff, #40a9ff); color: #fff; display: flex; align-items: center; justify-content: center; font-weight: 600; }
  h3 { margin: 0; font-size: 17px; }
  .emp-no { margin-left: 8px; font-size: 12px; color: #909399; font-weight: normal; }
  p { margin: 4px 0 0; font-size: 13px; color: #606266; }
}
.emp-stats { margin-left: auto; display: flex; gap: 18px; text-align: center;
  b { display: block; font-size: 20px; color: #303133; &.danger { color: #dc2626; } }
  span { font-size: 12px; color: #909399; }
}
.block { margin-bottom: 18px;
  .label { font-size: 13px; font-weight: 600; margin-bottom: 8px; color: #303133; }
  .hint { font-weight: normal; color: #909399; font-size: 12px; margin-left: 6px; }
}
.rule-tags { display: flex; flex-wrap: wrap; gap: 6px; }
.month-bars { display: flex; align-items: flex-end; gap: 6px; height: 90px; padding: 4px 0; overflow-x: auto; }
.bar-col { display: flex; flex-direction: column; align-items: center; gap: 4px; min-width: 28px;
  .bar { width: 16px; background: #1890ff; border-radius: 3px 3px 0 0; }
  span { font-size: 11px; color: #909399; }
}
.risk-high { color: #dc2626; font-weight: 600; }
.risk-mid { color: #d97706; }
.clickable-table :deep(tr) { cursor: pointer; }
</style>
