<template>
  <Teleport to="body">
    <Transition name="cmd-fade">
      <div v-if="open" class="cmd-overlay" @click.self="close" @keydown="onKeydown">
        <section class="cmd-dialog" role="dialog" aria-modal="true" aria-label="全局快速检索与命令面板">
          <header class="cmd-search">
            <el-icon class="cmd-search-icon" :size="18"><Search /></el-icon>
            <input
              ref="inputRef"
              v-model.trim="query"
              type="text"
              placeholder="搜索功能页面、台账、工具或快速操作…"
              autocomplete="off"
              @keydown.down.prevent="move(1)"
              @keydown.up.prevent="move(-1)"
              @keydown.enter.prevent="executeActive"
            />
            <button v-if="query" type="button" class="cmd-clear" aria-label="清空输入" @click="query = ''">清除</button>
            <kbd class="cmd-esc" @click="close">ESC</kbd>
          </header>

          <div ref="listRef" class="cmd-body">
            <template v-if="!query && recentEntries.length">
              <div class="cmd-section-head">
                <span>最近访问</span>
                <button type="button" @click="$emit('clear-recent')">清空记录</button>
              </div>
              <button
                v-for="entry in recentEntries"
                :key="entry.key"
                type="button"
                class="cmd-item"
                :class="{ active: activeIndex === entry.flatIndex }"
                :data-index="entry.flatIndex"
                @mouseenter="activeIndex = entry.flatIndex"
                @click="runEntry(entry)"
              >
                <span class="cmd-item-icon recent"><el-icon :size="16"><Clock /></el-icon></span>
                <span class="cmd-item-copy">
                  <strong>{{ entry.title }}</strong>
                  <small>{{ entry.subtitle }}</small>
                </span>
                <span class="cmd-item-meta">直达</span>
                <el-icon class="cmd-arrow"><ArrowRight /></el-icon>
              </button>
            </template>

            <template v-for="section in visibleSections" :key="section.label">
              <div class="cmd-section-head">
                <span>{{ section.label }}</span>
                <em>{{ section.entries.length }} 项</em>
              </div>
              <button
                v-for="entry in section.entries"
                :key="entry.key"
                type="button"
                class="cmd-item"
                :class="{ active: activeIndex === entry.flatIndex }"
                :data-index="entry.flatIndex"
                @mouseenter="activeIndex = entry.flatIndex"
                @click="runEntry(entry)"
              >
                <span class="cmd-item-icon" :class="{ action: entry.kind === 'action' }">
                  <el-icon :size="16"><component :is="entry.icon" /></el-icon>
                </span>
                <span class="cmd-item-copy">
                  <strong>{{ entry.title }}</strong>
                  <small>{{ entry.subtitle }}</small>
                </span>
                <span v-if="entry.tag" class="cmd-item-meta">{{ entry.tag }}</span>
                <el-icon class="cmd-arrow"><ArrowRight /></el-icon>
              </button>
            </template>

            <div v-if="!flatEntries.length" class="cmd-empty">
              <el-icon :size="26"><Search /></el-icon>
              <strong>未找到匹配 “{{ query }}” 的功能或命令</strong>
              <span>试试输入关键词，如“审计”“案件”“线索”“周报”“报表”“同步”</span>
            </div>
          </div>

          <footer class="cmd-footer">
            <span><kbd>↑</kbd><kbd>↓</kbd> 选择</span>
            <span><kbd>↵</kbd> 打开</span>
            <span><kbd>ESC</kbd> 关闭</span>
            <span class="cmd-footer-count">共 {{ flatEntries.length }} 项可用</span>
          </footer>
        </section>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup lang="ts">
import { computed, nextTick, ref, watch, type Component } from 'vue'
import { ArrowRight, Clock, Search } from '@element-plus/icons-vue'

export interface PaletteItem {
  id: string
  title: string
  subtitle: string
  group: string
  path?: string
  icon: Component
  keywords?: string
  tag?: string
  kind: 'route' | 'action'
  action?: () => void
}

export interface RecentVisit {
  path: string
  title: string
  module: string
  visitedAt: number
}

interface FlatEntry extends PaletteItem {
  key: string
  flatIndex: number
}

const props = defineProps<{
  open: boolean
  items: PaletteItem[]
  recentVisits: RecentVisit[]
}>()

const emit = defineEmits<{
  close: []
  navigate: [path: string]
  'clear-recent': []
}>()

const query = ref('')
const activeIndex = ref(0)
const inputRef = ref<HTMLInputElement | null>(null)
const listRef = ref<HTMLElement | null>(null)

const filteredItems = computed(() => {
  const term = query.value.toLowerCase()
  if (!term) return props.items
  return props.items.filter(item => {
    const haystack = `${item.title} ${item.subtitle} ${item.group} ${item.path || ''} ${item.keywords || ''}`.toLowerCase()
    return term.split(/\s+/).every(part => haystack.includes(part))
  })
})

const structured = computed(() => {
  let cursor = 0
  const recent: FlatEntry[] = []

  if (!query.value && props.recentVisits.length) {
    for (const item of props.recentVisits.slice(0, 4)) {
      recent.push({
        id: `recent-${item.path}`,
        key: `recent-${item.path}`,
        title: item.title,
        subtitle: item.module,
        group: '最近访问',
        path: item.path,
        icon: Clock,
        kind: 'route',
        flatIndex: cursor++,
      })
    }
  }

  const groupMap = new Map<string, FlatEntry[]>()
  const limitPerQuery = query.value ? filteredItems.value : filteredItems.value.slice(0, 18)
  for (const item of limitPerQuery) {
    const list = groupMap.get(item.group) || []
    list.push({ ...item, key: `${item.kind}-${item.id}`, flatIndex: cursor++ })
    groupMap.set(item.group, list)
  }

  const sections = Array.from(groupMap.entries()).map(([label, entries]) => ({ label, entries }))
  const flat = [...recent, ...sections.flatMap(section => section.entries)]
  return { recent, sections, flat }
})

const recentEntries = computed(() => structured.value.recent)
const visibleSections = computed(() => structured.value.sections)
const flatEntries = computed(() => structured.value.flat)

watch(() => props.open, async (opened) => {
  if (opened) {
    query.value = ''
    activeIndex.value = 0
    await nextTick()
    inputRef.value?.focus()
  }
})

watch(query, () => {
  activeIndex.value = 0
})

function close() {
  emit('close')
}

function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape') {
    event.preventDefault()
    close()
  }
}

function move(delta: number) {
  const total = flatEntries.value.length
  if (!total) return
  activeIndex.value = (activeIndex.value + delta + total) % total
  nextTick(() => {
    const el = listRef.value?.querySelector<HTMLElement>(`[data-index="${activeIndex.value}"]`)
    el?.scrollIntoView({ block: 'nearest' })
  })
}

function runEntry(entry: FlatEntry) {
  close()
  if (entry.kind === 'action' && entry.action) {
    entry.action()
  } else if (entry.path) {
    emit('navigate', entry.path)
  }
}

function executeActive() {
  const entry = flatEntries.value[activeIndex.value]
  if (entry) runEntry(entry)
}
</script>

<style scoped>
.cmd-overlay {
  position: fixed;
  inset: 0;
  z-index: var(--z-command);
  display: grid;
  justify-items: center;
  align-items: start;
  padding: min(12vh, 96px) 16px 24px;
  background: rgba(12, 34, 40, 0.38);
  backdrop-filter: blur(4px);
}

.cmd-dialog {
  width: min(620px, 100%);
  max-height: min(560px, 76vh);
  display: flex;
  flex-direction: column;
  overflow: hidden;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  background: var(--color-surface);
  box-shadow: var(--shadow-float);
}

.cmd-search {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 0 16px;
  height: 54px;
  border-bottom: 1px solid var(--color-border);
  background: var(--color-surface);
}

.cmd-search-icon {
  color: var(--linsy-immersive);
  flex-shrink: 0;
}

.cmd-search input {
  flex: 1;
  min-width: 0;
  height: 100%;
  border: 0;
  outline: 0;
  color: var(--color-text);
  font-size: 14px;
  background: transparent;
}

.cmd-search input::placeholder {
  color: var(--color-text-tertiary);
}

.cmd-clear {
  padding: 4px 8px;
  border: 0;
  border-radius: var(--radius-xs);
  color: var(--color-text-secondary);
  font-size: 12px;
  background: var(--color-surface-soft);
  cursor: pointer;
}

.cmd-clear:hover {
  color: var(--color-text);
  background: var(--color-surface-muted);
}

.cmd-esc {
  padding: 3px 7px;
  border: 1px solid var(--color-border);
  border-radius: 6px;
  color: var(--color-text-tertiary);
  font-family: var(--font-mono);
  font-size: 11px;
  background: var(--color-surface-soft);
  cursor: pointer;
}

.cmd-body {
  flex: 1;
  overflow-y: auto;
  padding: 8px 10px 12px;
}

.cmd-section-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 10px 6px;
  color: var(--color-text-tertiary);
  font-size: 11px;
  font-weight: var(--weight-semibold);
  letter-spacing: 0.04em;
}

.cmd-section-head em {
  font-style: normal;
  font-variant-numeric: tabular-nums;
}

.cmd-section-head button {
  padding: 2px 6px;
  border: 0;
  border-radius: 6px;
  color: var(--color-text-tertiary);
  font-size: 11px;
  background: transparent;
  cursor: pointer;
}

.cmd-section-head button:hover {
  color: var(--linsy-immersive);
  background: var(--color-surface-soft);
}

.cmd-item {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 11px;
  padding: 9px 10px;
  border: 1px solid transparent;
  border-radius: 10px;
  color: var(--color-text);
  text-align: left;
  background: transparent;
  cursor: pointer;
  transition: background-color 110ms ease, border-color 110ms ease;
}

.cmd-item.active {
  border-color: rgba(0, 88, 109, 0.14);
  background: var(--linsy-immersive-soft);
}

.cmd-item-icon {
  width: 32px;
  height: 32px;
  display: grid;
  place-items: center;
  flex-shrink: 0;
  border-radius: 8px;
  color: var(--linsy-immersive);
  background: var(--color-surface-soft);
}

.cmd-item.active .cmd-item-icon {
  color: white;
  background: var(--linsy-immersive);
}

.cmd-item-icon.action {
  color: var(--linsy-accent-text);
  background: var(--linsy-vitality-soft);
}

.cmd-item.active .cmd-item-icon.action {
  color: white;
  background: var(--linsy-accent-text);
}

.cmd-item-copy {
  min-width: 0;
  flex: 1;
}

.cmd-item-copy strong,
.cmd-item-copy small {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.cmd-item-copy strong {
  font-size: 13px;
  font-weight: var(--weight-semibold);
}

.cmd-item-copy small {
  margin-top: 1px;
  color: var(--color-text-tertiary);
  font-size: 12px;
}

.cmd-item-meta {
  padding: 2px 7px;
  border-radius: 6px;
  color: var(--color-text-secondary);
  font-size: 11px;
  background: var(--color-surface-soft);
}

.cmd-item.active .cmd-item-meta {
  color: var(--linsy-immersive-deep);
  background: rgba(255, 255, 255, 0.8);
}

.cmd-arrow {
  color: var(--color-text-tertiary);
  opacity: 0;
  transition: opacity 110ms ease, transform 110ms ease;
}

.cmd-item.active .cmd-arrow {
  color: var(--linsy-immersive);
  opacity: 1;
  transform: translateX(2px);
}

.cmd-empty {
  display: grid;
  justify-items: center;
  gap: 8px;
  padding: 44px 20px;
  color: var(--color-text-tertiary);
  text-align: center;
}

.cmd-empty strong {
  color: var(--color-text);
  font-size: 14px;
}

.cmd-empty span {
  font-size: 12px;
}

.cmd-footer {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 10px 16px;
  border-top: 1px solid var(--color-border);
  color: var(--color-text-tertiary);
  font-size: 12px;
  background: var(--color-surface-soft);
}

.cmd-footer span {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.cmd-footer kbd {
  min-width: 20px;
  height: 20px;
  display: inline-grid;
  place-items: center;
  padding: 0 5px;
  border: 1px solid var(--color-border);
  border-radius: 5px;
  color: var(--color-text-secondary);
  font-family: var(--font-mono);
  font-size: 11px;
  background: white;
}

.cmd-footer-count {
  margin-left: auto;
  font-variant-numeric: tabular-nums;
}

.cmd-fade-enter-active,
.cmd-fade-leave-active {
  transition: opacity 160ms ease;
}

.cmd-fade-enter-active .cmd-dialog,
.cmd-fade-leave-active .cmd-dialog {
  transition: transform 180ms var(--ease-out), opacity 160ms ease;
}

.cmd-fade-enter-from,
.cmd-fade-leave-to {
  opacity: 0;
}

.cmd-fade-enter-from .cmd-dialog,
.cmd-fade-leave-to .cmd-dialog {
  opacity: 0;
  transform: translateY(-10px) scale(0.985);
}
</style>
