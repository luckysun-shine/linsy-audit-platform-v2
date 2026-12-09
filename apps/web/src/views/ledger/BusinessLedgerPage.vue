<template>
  <div class="ledger-page">
    <header class="page-intro">
      <div>
        <p>{{ config.eyebrow }}</p>
        <h1>{{ config.title }}</h1>
        <span>{{ config.description }}</span>
      </div>
      <div class="intro-actions">
        <button type="button" @click="notifyInfo('双击单元格即可快速编辑字段，点击「详情」可打开完整记录抽屉')">
          <el-icon><QuestionFilled /></el-icon>使用说明
        </button>
        <button type="button" @click="notifyInfo('操作日志由后台审计服务自动留痕记录')">
          <el-icon><Clock /></el-icon>操作记录
        </button>
      </div>
    </header>

    <section class="summary-grid" aria-label="模块数据概览">
      <article v-for="metric in config.metrics" :key="metric.label" :class="metric.tone">
        <div>
          <span>{{ metric.label }}</span>
          <strong class="tabular-nums">{{ metric.value }}</strong>
          <small>{{ metric.note }}</small>
        </div>
        <i><el-icon><component :is="metricIcons[metric.tone]" /></el-icon></i>
      </article>
    </section>

    <SmartLedger
      :title="config.ledgerTitle"
      :subtitle="config.ledgerSubtitle"
      :rows="rows"
      :columns="config.columns"
      :views="config.views"
      :search-placeholder="config.searchPlaceholder"
      @create="openCreate"
      @open="openRecord"
      @update="updateCell"
      @refresh="notifySuccess('台账数据已刷新')"
      @import="notifyInfo('请使用标准 Excel 模板在对应业务模块执行批量导入')"
    />

    <RecordDrawer
      :open="drawerOpen"
      :title="selectedRecord ? `编辑${config.title.replace('台账', '')}` : `新建${config.title.replace('台账', '')}`"
      :eyebrow="config.eyebrow"
      :description="selectedRecord ? `记录编号：${selectedRecord.code || selectedRecord.username || selectedRecord.id}` : '填写业务信息并保存至统一台账'"
      :fields="config.fields"
      :record="selectedRecord"
      @close="drawerOpen = false"
      @save="saveRecord"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, ref, shallowRef, watch } from 'vue'
import { Bell, CircleCheck, Clock, DataLine, QuestionFilled, TrendCharts } from '@element-plus/icons-vue'
import SmartLedger from '@/components/ledger/SmartLedger.vue'
import RecordDrawer from '@/components/ledger/RecordDrawer.vue'
import { ledgerModules } from '@/config/ledgerModules'
import { notifyInfo, notifySuccess } from '@/utils/feedback'
import type { LedgerRow } from '@/types/ledger'

const props = defineProps<{ moduleKey: string }>()
const config = computed(() => ledgerModules[props.moduleKey] || ledgerModules.department)
const rows = ref<LedgerRow[]>(structuredClone(config.value.rows))
const drawerOpen = ref(false)
const selectedRecord = ref<LedgerRow | null>(null)
const metricIcons = shallowRef({ blue: DataLine, green: CircleCheck, orange: Bell, purple: TrendCharts })

watch(
  () => props.moduleKey,
  () => {
    rows.value = structuredClone(config.value.rows)
    drawerOpen.value = false
  },
)

function openCreate() {
  selectedRecord.value = null
  drawerOpen.value = true
}

function openRecord(row: LedgerRow) {
  selectedRecord.value = row
  drawerOpen.value = true
}

function updateCell(row: LedgerRow, key: string, value: unknown) {
  const target = rows.value.find(item => item.id === row.id)
  if (target) target[key] = value
  notifySuccess('字段已更新并记录操作日志')
}

function saveRecord(record: Record<string, unknown>, mode: 'draft' | 'submit') {
  if (record.id) {
    const index = rows.value.findIndex(item => item.id === record.id)
    if (index >= 0) rows.value[index] = { ...rows.value[index], ...record } as LedgerRow
  } else {
    const id = Date.now()
    const prefix =
      props.moduleKey === 'audit'
        ? 'SJ'
        : props.moduleKey === 'inquiry'
          ? 'ZX'
          : props.moduleKey === 'users'
            ? 'U'
            : 'GL'
    rows.value.unshift({
      id,
      code: `${prefix}2026-${String(rows.value.length + 1).padStart(3, '0')}`,
      status: mode === 'draft' ? 'pending' : 'active',
      progress: 0,
      updatedAt: '刚刚',
      createdAt: new Date().toISOString().slice(0, 10),
      ...record,
    } as LedgerRow)
  }
  drawerOpen.value = false
  notifySuccess(mode === 'draft' ? '草稿已保存' : '记录已保存并写入操作日志')
}
</script>

<style scoped>
.ledger-page {
  max-width: 1680px;
  margin: 0 auto;
  padding: 24px 28px 40px;
}

.page-intro {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 20px;
  margin-bottom: 18px;
}

.page-intro p {
  margin: 0 0 6px;
  color: var(--linsy-accent-text);
  font-size: 11px;
  font-weight: var(--weight-semibold);
  letter-spacing: 0.14em;
}

.page-intro h1 {
  margin: 0;
  color: var(--color-text);
  font-size: 26px;
  font-weight: var(--weight-semibold);
  letter-spacing: -0.02em;
}

.page-intro span {
  display: block;
  max-width: 720px;
  margin-top: 6px;
  color: var(--color-text-secondary);
  font-size: 13px;
  line-height: 1.65;
}

.intro-actions {
  display: flex;
  gap: 8px;
}

.intro-actions button {
  height: 36px;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 0 13px;
  border: 1px solid var(--color-border-strong);
  border-radius: var(--radius-sm);
  color: var(--color-text-secondary);
  font-size: 13px;
  background: var(--color-surface);
  cursor: pointer;
  transition: border-color var(--motion-fast), color var(--motion-fast);
}

.intro-actions button:hover {
  border-color: var(--linsy-immersive);
  color: var(--linsy-immersive);
}

.summary-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
  margin-bottom: 16px;
}

.summary-grid article {
  display: flex;
  align-items: center;
  justify-content: space-between;
  min-width: 0;
  padding: 18px 20px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  box-shadow: var(--shadow-card);
}

.summary-grid span,
.summary-grid strong,
.summary-grid small {
  display: block;
}

.summary-grid span {
  color: var(--color-text-secondary);
  font-size: 13px;
}

.summary-grid strong {
  margin: 6px 0 4px;
  color: var(--color-text);
  font-family: var(--font-mono);
  font-size: 24px;
  font-weight: var(--weight-semibold);
}

.summary-grid small {
  overflow: hidden;
  color: var(--color-text-tertiary);
  font-size: 12px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.summary-grid i {
  width: 42px;
  height: 42px;
  display: grid;
  place-items: center;
  border-radius: 12px;
  font-size: 19px;
}

.summary-grid .blue i {
  color: var(--linsy-immersive);
  background: var(--linsy-immersive-soft);
}

.summary-grid .green i {
  color: var(--color-success);
  background: var(--color-success-soft);
}

.summary-grid .orange i {
  color: var(--color-warning);
  background: var(--color-warning-soft);
}

.summary-grid .purple i {
  color: var(--color-purple);
  background: var(--color-purple-soft);
}

@media (max-width: 980px) {
  .summary-grid {
    grid-template-columns: repeat(2, 1fr);
  }
}

@media (max-width: 700px) {
  .ledger-page {
    padding: 18px 16px 32px;
  }

  .page-intro {
    flex-direction: column;
  }

  .intro-actions {
    display: none;
  }
}

@media (max-width: 480px) {
  .summary-grid {
    gap: 10px;
  }

  .summary-grid article {
    padding: 14px;
  }

  .summary-grid i {
    display: none;
  }
}
</style>
