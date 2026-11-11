<template>
  <div class="ledger-page">
    <header class="page-intro">
      <div><p>{{ config.eyebrow }}</p><h1>{{ config.title }}</h1><span>{{ config.description }}</span></div>
      <div class="intro-actions"><button type="button"><el-icon><QuestionFilled /></el-icon>使用说明</button><button type="button"><el-icon><Clock /></el-icon>操作记录</button></div>
    </header>

    <section class="summary-grid" aria-label="模块数据概览">
      <article v-for="metric in config.metrics" :key="metric.label" :class="metric.tone">
        <div><span>{{ metric.label }}</span><strong>{{ metric.value }}</strong><small>{{ metric.note }}</small></div>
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
      @refresh="notify('数据已刷新')"
      @import="notify('已打开导入向导，后续将接入 Excel 字段映射')"
    />

    <RecordDrawer
      :open="drawerOpen"
      :title="selectedRecord ? `编辑${config.title.replace('台账','')}` : `新建${config.title.replace('台账','')}`"
      :eyebrow="config.eyebrow"
      :description="selectedRecord ? `记录编号：${selectedRecord.code || selectedRecord.username || selectedRecord.id}` : '填写业务信息并保存至统一台账'"
      :fields="config.fields"
      :record="selectedRecord"
      @close="drawerOpen = false"
      @save="saveRecord"
    />

    <Transition name="toast"><div v-if="toast" class="page-toast" role="status"><el-icon><CircleCheck /></el-icon>{{ toast }}</div></Transition>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, shallowRef, watch } from 'vue'
import { Bell, CircleCheck, Clock, DataLine, QuestionFilled, TrendCharts } from '@element-plus/icons-vue'
import SmartLedger from '@/components/ledger/SmartLedger.vue'
import RecordDrawer from '@/components/ledger/RecordDrawer.vue'
import { ledgerModules } from '@/config/ledgerModules'
import type { LedgerRow } from '@/types/ledger'

const props = defineProps<{ moduleKey: string }>()
const config = computed(() => ledgerModules[props.moduleKey] || ledgerModules.department)
const rows = ref<LedgerRow[]>(structuredClone(config.value.rows))
const drawerOpen = ref(false)
const selectedRecord = ref<LedgerRow | null>(null)
const toast = ref('')
let toastTimer: number | undefined
const metricIcons = shallowRef({ blue: DataLine, green: CircleCheck, orange: Bell, purple: TrendCharts })

watch(() => props.moduleKey, () => { rows.value = structuredClone(config.value.rows); drawerOpen.value = false })
function openCreate() { selectedRecord.value = null; drawerOpen.value = true }
function openRecord(row: LedgerRow) { selectedRecord.value = row; drawerOpen.value = true }
function updateCell(row: LedgerRow, key: string, value: unknown) {
  const target = rows.value.find(item => item.id === row.id)
  if (target) target[key] = value
  notify('字段已更新并记录操作日志')
}
function saveRecord(record: Record<string, unknown>, mode: 'draft' | 'submit') {
  if (record.id) {
    const index = rows.value.findIndex(item => item.id === record.id)
    if (index >= 0) rows.value[index] = { ...rows.value[index], ...record } as LedgerRow
  } else {
    const id = Date.now()
    const prefix = props.moduleKey === 'audit' ? 'SJ' : props.moduleKey === 'inquiry' ? 'ZX' : props.moduleKey === 'users' ? 'U' : 'GL'
    rows.value.unshift({ id, code: `${prefix}2026-${String(rows.value.length + 1).padStart(3, '0')}`, status: mode === 'draft' ? 'pending' : 'active', progress: 0, updatedAt: '刚刚', createdAt: new Date().toISOString().slice(0, 10), ...record } as LedgerRow)
  }
  drawerOpen.value = false
  notify(mode === 'draft' ? '草稿已保存' : '记录已保存并写入操作日志')
}
function notify(message: string) { toast.value = message; window.clearTimeout(toastTimer); toastTimer = window.setTimeout(() => { toast.value = '' }, 2600) }
</script>

<style scoped>
.ledger-page { max-width: 1680px; margin: 0 auto; padding: 28px 30px 42px; }.page-intro { display: flex; align-items: flex-end; justify-content: space-between; gap: 20px; margin-bottom: 20px; }.page-intro p { margin: 0 0 6px; color: var(--linsy-vitality-strong); font-size:11px; font-weight: 800; letter-spacing: .16em; }.page-intro h1 { margin: 0; color: var(--linsy-immersive-deep); font-size: 28px; letter-spacing: -.04em; }.page-intro span { display: block; max-width: 720px; margin-top: 7px; color: var(--color-text-secondary); font-size: 11px; line-height: 1.7; }.intro-actions { display: flex; gap: 8px; }.intro-actions button { display: flex; align-items: center; gap: 6px; padding: 8px 11px; border: 1px solid var(--color-border); border-radius: 10px; color: var(--color-text-secondary); font-size:12px; background: rgba(255,255,255,.8); cursor: pointer; }.summary-grid { display: grid; grid-template-columns: repeat(4,1fr); gap: 14px; margin-bottom: 18px; }.summary-grid article { display: flex; align-items: center; justify-content: space-between; min-width: 0; padding: 17px 18px; border: 1px solid rgba(0,88,109,.055); border-radius: var(--radius-md); background: white; box-shadow: var(--shadow-card); }.summary-grid span,.summary-grid strong,.summary-grid small { display: block; }.summary-grid span { color: var(--color-text-secondary); font-size:12px; }.summary-grid strong { margin: 5px 0 4px; color: var(--color-text); font-size: 21px; }.summary-grid small { overflow: hidden; color: var(--color-text-tertiary); font-size:11px; text-overflow: ellipsis; white-space: nowrap; }.summary-grid i { width: 40px; height: 40px; display: grid; place-items: center; border-radius: 13px; font-size: 18px; }.summary-grid .blue i { color: var(--linsy-immersive); background: var(--linsy-immersive-soft); }.summary-grid .green i { color: #078d77; background: var(--linsy-vitality-soft); }.summary-grid .orange i { color: var(--color-warning); background: var(--color-warning-soft); }.summary-grid .purple i { color: var(--color-purple); background: var(--color-purple-soft); }.page-toast { position: fixed; z-index: 300; right: 28px; bottom: 28px; display: flex; align-items: center; gap: 7px; padding: 12px 15px; border-radius: 11px; color: white; font-size: 11px; background: var(--linsy-immersive-deep); box-shadow: var(--shadow-float); }.toast-enter-active,.toast-leave-active { transition: var(--motion); }.toast-enter-from,.toast-leave-to { opacity: 0; transform: translateY(10px); }
@media (max-width: 980px) { .summary-grid { grid-template-columns: repeat(2,1fr); } }.page-intro { align-items: flex-start; }
@media (max-width: 700px) { .ledger-page { padding: 20px 16px 32px; }.page-intro { flex-direction: column; }.intro-actions { display: none; } }
@media (max-width: 480px) { .summary-grid { grid-template-columns: 1fr 1fr; gap: 9px; }.summary-grid article { padding: 13px; }.summary-grid i { display: none; } }
</style>
