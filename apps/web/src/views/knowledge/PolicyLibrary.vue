<template>
  <div class="policy-page">
    <header class="hero">
      <div>
        <p>POLICY LIBRARY</p>
        <h1>制度库</h1>
        <span>按林氏家园企标制度清单维护生效中制度，支持分类、密级和归属部门检索，并可直接查阅制度原文。</span>
      </div>
      <div class="hero-meta">
        <small>采集时间 {{ catalog.collectedAt || '—' }}</small>
        <strong>{{ catalog.filter || '状态 = 生效中' }}</strong>
      </div>
    </header>

    <section class="source-note">
      <span>制度清单</span>
      <p>当前制度库已按《制度列表》接入 {{ catalog.total || summary.total }} 条生效中制度，并挂接 {{ catalog.fileCount || summary.files || 0 }} 份制度原文。</p>
    </section>

    <section class="metrics" aria-label="制度库概览">
      <article>
        <span>生效中制度</span>
        <strong>{{ catalog.total || 0 }}</strong>
        <small>与制度列表分页统计一致</small>
      </article>
      <article>
        <span>已接入原文</span>
        <strong>{{ catalog.fileCount || summary.files || 0 }}</strong>
        <small>打开条目即可阅读 PDF 正文</small>
      </article>
      <article>
        <span>机密 / 绝密</span>
        <strong>{{ confidentialTotal }}</strong>
        <small>按制度密级统计</small>
      </article>
      <article>
        <span>流程类文件</span>
        <strong>{{ processTotal }}</strong>
        <small>其余为制度类文件</small>
      </article>
    </section>

    <section class="workspace">
      <aside>
        <h2>制度分类</h2>
        <button type="button" :class="{ active: !categoryL1 && !categoryL2 }" @click="clearCategory">全部制度</button>
        <div v-for="group in facets.categories" :key="group.value" class="category-group">
          <button type="button" :class="{ active: categoryL1 === group.value && !categoryL2 }" @click="selectCategory(group.value)">
            <span>{{ group.value }}</span><em>{{ group.count }}</em>
          </button>
          <button
            v-for="child in group.children"
            :key="`${group.value}-${child.value}`"
            type="button"
            class="child"
            :class="{ active: categoryL1 === group.value && categoryL2 === child.value }"
            @click="selectCategory(group.value, child.value)"
          >
            <span>{{ child.value }}</span><em>{{ child.count }}</em>
          </button>
        </div>
      </aside>

      <main>
        <div class="toolbar">
          <el-input v-model="query" clearable placeholder="搜索制度标题、编码、部门或创建人" style="flex: 1; min-width: 240px" />
          <el-select v-model="departmentL1" filterable clearable placeholder="归属部门" style="width: 168px">
            <el-option v-for="item in facets.departments" :key="item.value" :label="`${item.value}（${item.count}）`" :value="item.value" />
          </el-select>
          <el-select v-model="secretLevel" filterable clearable placeholder="密级" style="width: 120px">
            <el-option v-for="item in facets.secretLevels" :key="item.value" :label="item.value" :value="item.value" />
          </el-select>
          <el-select v-model="docType" filterable clearable placeholder="制度类型" style="width: 128px">
            <el-option v-for="item in facets.docTypes" :key="item.value" :label="item.value" :value="item.value" />
          </el-select>
        </div>

        <div class="result-bar">
          <span>筛选结果 {{ filtered.length }} / {{ items.length }} 条</span>
          <button type="button" @click="resetFilters">重置筛选</button>
        </div>

        <div class="policy-list">
          <button
            v-for="item in paged"
            :key="item.id"
            type="button"
            class="policy-row"
            :class="{ selected: selected?.id === item.id }"
            @click="openPolicy(item)"
          >
            <span class="seq">{{ item.sequence }}</span>
            <span class="main">
              <strong>{{ item.title }}</strong>
              <small>{{ item.code }} · {{ item.version }} · {{ item.docType }} · {{ item.creator || '—' }}</small>
              <small>{{ item.category }} · {{ item.owner }} · 生效 {{ item.effectiveFrom || '—' }} · 阅读 {{ item.readCount }}</small>
            </span>
            <span class="meta">
              <em :class="['secret', secretClass(item.secretLevel)]">{{ item.secretLevel }}</em>
              <span class="ui-status ui-status--success">{{ item.statusLabel }}</span>
              <span class="file-flag">{{ item.hasFile ? '可阅读原文' : '原文待接入' }}</span>
            </span>
          </button>
          <div v-if="!filtered.length" class="empty">没有匹配的制度</div>
        </div>

        <div class="pager">
          <el-pagination
            v-model:current-page="page"
            v-model:page-size="pageSize"
            background
            layout="total, sizes, prev, pager, next"
            :total="filtered.length"
            :page-sizes="[20, 50, 100]"
          />
        </div>
      </main>
    </section>

    <Teleport to="body">
      <div v-if="selected" class="reader-layer" @keydown.esc="closeReader">
        <button type="button" class="reader-mask" aria-label="关闭制度原文" @click="closeReader"></button>
        <section class="reader" role="dialog" aria-modal="true" :aria-label="selected.title">
          <header>
            <div>
              <small>{{ selected.code }} · {{ selected.version }} · {{ selected.docType }}</small>
              <h2>{{ selected.title }}</h2>
              <p>{{ selected.category }} · {{ selected.owner }} · 生效 {{ selected.effectiveFrom || '—' }}</p>
            </div>
            <div class="reader-actions">
              <span :class="['secret', secretClass(selected.secretLevel)]">{{ selected.secretLevel }}</span>
              <button type="button" :disabled="!fileUrl" @click="downloadFile">下载原文</button>
              <button type="button" class="close" @click="closeReader">关闭</button>
            </div>
          </header>
          <dl class="reader-meta">
            <div><dt>归属部门</dt><dd>{{ selected.owner }}</dd></div>
            <div><dt>创建人</dt><dd>{{ selected.creator || '—' }}</dd></div>
            <div><dt>阅读数</dt><dd>{{ selected.readCount }}</dd></div>
            <div><dt>原文文件</dt><dd>{{ selected.fileName || '尚未接入' }}</dd></div>
          </dl>
          <section v-if="selected.effectiveTo" class="warn">
            该制度页面状态为{{ selected.statusLabel }}，但废止时间填写为 {{ selected.effectiveTo }}，已按制度列表原样保留。
          </section>
          <div class="reader-body">
            <p v-if="fileLoading" class="reader-state">正在加载制度原文…</p>
            <p v-else-if="fileError" class="reader-state">{{ fileError }}</p>
            <iframe v-else-if="fileUrl" class="reader-frame" :src="fileUrl" :title="`${selected.title} 原文`"></iframe>
            <p v-else class="reader-state">当前制度尚未接入原文文件。</p>
          </div>
        </section>
      </div>
    </Teleport>

    <Transition name="toast"><div v-if="toast" class="toast">{{ toast }}</div></Transition>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { intelligenceKnowledgeRepository, type KnowledgeDocument, type KnowledgeFacet, type KnowledgeWorkspace } from '@/api/intelligenceKnowledge'

const workspace = ref<KnowledgeWorkspace | null>(null)
const query = ref('')
const categoryL1 = ref('')
const categoryL2 = ref('')
const departmentL1 = ref('')
const secretLevel = ref('')
const docType = ref('')
const page = ref(1)
const pageSize = ref(20)
const selected = ref<KnowledgeDocument | null>(null)
const toast = ref('')
const fileUrl = ref('')
const fileLoading = ref(false)
const fileError = ref('')
let timer: number | undefined
let fileRequest = 0

const items = computed(() => workspace.value?.items || [])
const summary = computed(() => workspace.value?.summary || { total: 0, published: 0, pending: 0, expiring: 0, files: 0 })
const catalog = computed(() => workspace.value?.catalog || { total: 0, fileCount: 0, collectedAt: '', filter: '' })
const facets = computed(() => workspace.value?.facets || { categories: [], departments: [], secretLevels: [], docTypes: [] })
const confidentialTotal = computed(() => items.value.filter(item => item.secretLevel === '机密' || item.secretLevel === '绝密').length)
const processTotal = computed(() => items.value.filter(item => item.docType === '流程').length)

const filtered = computed(() => {
  const keyword = query.value.trim().toLowerCase()
  return items.value.filter(item => {
    const haystack = [item.title, item.code, item.category, item.owner, item.creator, item.secretLevel, item.docType, item.version].join(' ').toLowerCase()
    return (!keyword || haystack.includes(keyword))
      && (!categoryL1.value || item.categoryL1 === categoryL1.value)
      && (!categoryL2.value || item.categoryL2 === categoryL2.value)
      && (!departmentL1.value || item.departmentL1 === departmentL1.value)
      && (!secretLevel.value || item.secretLevel === secretLevel.value)
      && (!docType.value || item.docType === docType.value)
  })
})
const paged = computed(() => filtered.value.slice((page.value - 1) * pageSize.value, page.value * pageSize.value))

function notify(message: string) {
  toast.value = message
  window.clearTimeout(timer)
  timer = window.setTimeout(() => { toast.value = '' }, 2500)
}
function secretClass(level?: string) {
  if (level === '绝密') return 'top'
  if (level === '机密') return 'high'
  return 'normal'
}
function selectCategory(level1: string, level2 = '') {
  categoryL1.value = level1
  categoryL2.value = level2
}
function clearCategory() {
  categoryL1.value = ''
  categoryL2.value = ''
}
function resetFilters() {
  query.value = ''
  clearCategory()
  departmentL1.value = ''
  secretLevel.value = ''
  docType.value = ''
}
function revokeFile() {
  if (fileUrl.value) URL.revokeObjectURL(fileUrl.value)
  fileUrl.value = ''
}
async function readBlobError(blob: Blob) {
  if (!blob.type.includes('json') && blob.size > 8) return ''
  try {
    const payload = JSON.parse(await blob.text())
    return String(payload?.message || '制度原文加载失败')
  } catch {
    return blob.type.includes('json') ? '制度原文加载失败' : ''
  }
}
async function loadFile(item: KnowledgeDocument) {
  const requestId = ++fileRequest
  revokeFile()
  fileError.value = ''
  if (!item.hasFile) {
    fileLoading.value = false
    fileError.value = '当前制度尚未接入原文文件。'
    return
  }
  fileLoading.value = true
  try {
    const blob = await intelligenceKnowledgeRepository.policyFile(item.id)
    if (requestId !== fileRequest) return
    const error = await readBlobError(blob)
    if (error) {
      fileError.value = error
      return
    }
    fileUrl.value = URL.createObjectURL(new Blob([blob], { type: 'application/pdf' }))
  } catch (error: any) {
    if (requestId !== fileRequest) return
    fileError.value = error?.message || '制度原文加载失败'
  } finally {
    if (requestId === fileRequest) fileLoading.value = false
  }
}
function openPolicy(item: KnowledgeDocument) {
  selected.value = item
  void loadFile(item)
}
function closeReader() {
  selected.value = null
  fileRequest += 1
  fileLoading.value = false
  fileError.value = ''
  revokeFile()
}
function downloadFile() {
  if (!selected.value || !fileUrl.value) return
  const link = document.createElement('a')
  link.href = fileUrl.value
  link.download = selected.value.fileName || `${selected.value.title}.pdf`
  link.click()
}
function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape' && selected.value) closeReader()
}
async function load() {
  try {
    workspace.value = (await intelligenceKnowledgeRepository.knowledge('policies')).data
  } catch {
    notify('制度库接口暂不可用')
  }
}

watch([query, categoryL1, categoryL2, departmentL1, secretLevel, docType, pageSize], () => { page.value = 1 })
onMounted(() => {
  window.addEventListener('keydown', onKeydown)
  void load()
})
onUnmounted(() => {
  window.removeEventListener('keydown', onKeydown)
  closeReader()
})
</script>

<style scoped>
.policy-page{max-width:1800px;margin:0 auto;padding:28px 30px 50px;color:var(--color-text)}
.hero{display:flex;align-items:flex-end;justify-content:space-between;gap:24px}
.hero p{margin:0;color:var(--linsy-vitality-strong);font-size:12px;font-weight:800;letter-spacing:.15em}
.hero h1{margin:6px 0;color:var(--linsy-immersive-deep);font-size:32px}
.hero span{color:var(--color-text-secondary);font-size:14px}
.hero-meta{text-align:right}
.hero-meta small,.hero-meta strong{display:block}
.hero-meta small{color:var(--color-text-tertiary);font-size:12px}
.hero-meta strong{margin-top:4px;color:var(--linsy-immersive);font-size:13px}
.source-note{display:flex;align-items:center;gap:12px;margin:18px 0 13px;padding:11px 14px;border:1px solid #cde9e3;border-radius:12px;background:#f1fbf8}
.source-note>span{padding:4px 7px;border-radius:6px;color:#087d6d;font-size:11px;background:#dff7f0}
.source-note p{margin:0;color:var(--color-text-secondary);font-size:12px}
.metrics{display:grid;grid-template-columns:repeat(4,1fr);gap:11px;margin-bottom:13px}
.metrics article{padding:17px;border:1px solid rgba(0,88,109,.08);border-radius:14px;background:white;box-shadow:var(--shadow-card)}
.metrics span,.metrics strong,.metrics small{display:block}
.metrics span{color:var(--color-text-secondary);font-size:12px}
.metrics strong{margin:6px 0;font-size:25px;font-variant-numeric:tabular-nums}
.metrics small{color:var(--color-text-tertiary);font-size:11px}
.workspace{display:grid;grid-template-columns:228px 1fr;gap:13px}
.workspace>aside,.workspace>main{border:1px solid rgba(0,88,109,.08);border-radius:16px;background:white;box-shadow:var(--shadow-card)}
.workspace>aside{padding:15px;max-height:calc(100vh - 280px);overflow:auto}
.workspace aside h2{margin:0 0 10px;font-size:16px}
.workspace aside button{display:flex;align-items:center;justify-content:space-between;gap:8px;width:100%;padding:8px 10px;border:0;border-radius:8px;color:var(--color-text);text-align:left;background:transparent;cursor:pointer}
.workspace aside button.active{color:var(--linsy-immersive);font-weight:700;background:var(--linsy-vitality-soft)}
.workspace aside em{color:var(--color-text-tertiary);font-size:12px;font-style:normal}
.category-group{margin-top:4px}
.workspace aside .child{padding-left:22px;color:var(--color-text-secondary);font-size:13px}
.workspace>main{padding:16px}
.toolbar{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:12px}
.result-bar{display:flex;align-items:center;justify-content:space-between;margin-bottom:10px;color:var(--color-text-secondary);font-size:12px}
.result-bar button{border:0;color:var(--linsy-immersive);background:transparent;cursor:pointer}
.policy-list{display:grid;gap:8px}
.policy-row{display:grid;grid-template-columns:42px minmax(0,1fr) auto;gap:12px;align-items:center;width:100%;padding:12px 14px;border:1px solid var(--color-border);border-radius:12px;text-align:left;background:white;cursor:pointer}
.policy-row:hover,.policy-row.selected{border-color:#b7ddd4;background:#f4fbf8}
.policy-row .seq{color:var(--color-text-tertiary);font-size:12px;font-variant-numeric:tabular-nums}
.policy-row strong,.policy-row small{display:block}
.policy-row strong{font-size:14px;line-height:1.45}
.policy-row small{margin-top:3px;color:var(--color-text-tertiary);font-size:12px;line-height:1.45}
.policy-row .meta{display:flex;flex-wrap:wrap;justify-content:flex-end;gap:6px}
.secret,.file-flag{display:inline-flex;padding:3px 7px;border-radius:999px;font-size:12px;font-style:normal;font-weight:700}
.secret.normal{color:#4e6870;background:#edf3f2}
.secret.high{color:#8a5a10;background:#fff4dc}
.secret.top{color:#9a3d3d;background:#fdecec}
.file-flag{color:#0f6b5c;background:#e3f6f1}
.empty{padding:56px 12px;text-align:center;color:var(--color-text-tertiary)}
.pager{display:flex;justify-content:flex-end;margin-top:12px}
.warn{margin:0 22px 12px;padding:12px;border-radius:10px;color:#8a5a10;font-size:12px;line-height:1.6;background:#fff6e6}
.toast{position:fixed;z-index:500;right:28px;bottom:28px;padding:12px 15px;border-radius:10px;color:white;background:var(--linsy-immersive-deep)}
.reader-layer{position:fixed;inset:0;z-index:80;display:grid;place-items:center;padding:24px}
.reader-mask{position:absolute;inset:0;border:0;background:rgba(12,32,38,.46);cursor:pointer}
.reader{position:relative;display:flex;flex-direction:column;width:min(1120px,100%);height:min(92vh,980px);overflow:hidden;border-radius:18px;background:white;box-shadow:0 24px 60px rgba(8,36,42,.24)}
.reader header{display:flex;align-items:flex-start;justify-content:space-between;gap:16px;padding:20px 22px 12px}
.reader header small{color:var(--linsy-vitality-strong);font-size:12px;font-weight:700}
.reader header h2{margin:4px 0 0;font-size:22px}
.reader header p{margin:6px 0 0;color:var(--color-text-secondary);font-size:13px}
.reader-actions{display:flex;align-items:center;gap:8px}
.reader-actions button{padding:8px 12px;border:1px solid var(--color-border);border-radius:9px;background:white;cursor:pointer}
.reader-actions button:disabled{opacity:.45;cursor:not-allowed}
.reader-actions .close{border-color:var(--linsy-immersive);color:white;background:var(--linsy-immersive)}
.reader-meta{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin:0;padding:0 22px 12px}
.reader-meta div{padding:10px;border-radius:8px;background:#f7faf9}
.reader-meta dt{color:var(--color-text-tertiary);font-size:11px}
.reader-meta dd{margin:4px 0 0;font-size:13px;line-height:1.5}
.reader-body{flex:1;min-height:0;margin:0 22px 22px;border:1px solid var(--color-border);border-radius:12px;background:#f4f7f7;overflow:hidden}
.reader-frame{width:100%;height:100%;border:0;background:white}
.reader-state{margin:0;padding:48px 16px;text-align:center;color:var(--color-text-secondary)}
@media(max-width:1100px){.metrics{grid-template-columns:1fr 1fr}.workspace{grid-template-columns:1fr}.workspace>aside{max-height:280px}.reader-meta{grid-template-columns:1fr 1fr}}
@media(max-width:760px){.policy-page{padding:20px 14px}.hero{align-items:flex-start;flex-direction:column}.hero-meta{text-align:left}.metrics{grid-template-columns:1fr 1fr}.policy-row{grid-template-columns:32px minmax(0,1fr)}.policy-row .meta{grid-column:2;justify-content:flex-start}.reader-layer{padding:0}.reader{width:100%;height:100%;border-radius:0}.reader header,.reader-actions{flex-wrap:wrap}.reader-meta{grid-template-columns:1fr}}
</style>
