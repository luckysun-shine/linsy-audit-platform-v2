<template>
  <div class="skill-page">
    <header class="hero">
      <div>
        <p>POSITION SKILL LIBRARY</p>
        <h1>岗位技能库</h1>
        <span>同步明鉴审监岗位技能目录。本平台只提供查看、申请开通和提交技能需求，不提供技能新增或调整。</span>
      </div>
      <div class="hero-actions">
        <button type="button" @click="openRequirement">提交技能需求</button>
      </div>
    </header>

    <section class="source-note">
      <span>明鉴同步</span>
      <p>{{ workspace?.sourceNote || '正在加载岗位技能目录。' }}</p>
    </section>

    <section class="metrics" aria-label="岗位技能概览">
      <article>
        <span>可查看技能</span>
        <strong>{{ summary.total }}</strong>
        <small>{{ workspace?.complete ? '已按技能包完整接入' : `明鉴技能包共 ${workspace?.expectedSkillCount || 46} 项` }}</small>
      </article>
      <article>
        <span>公共技能</span>
        <strong>{{ summary.shared }}</strong>
        <small>跨岗位共用规程</small>
      </article>
      <article>
        <span>审计 / 监察</span>
        <strong>{{ summary.audit }} / {{ summary.supervision }}</strong>
        <small>按岗位条线划分</small>
      </article>
      <article>
        <span>我的申请</span>
        <strong>{{ summary.myApplications }}</strong>
        <small>{{ summary.pendingApplications }} 项待审核</small>
      </article>
    </section>

    <nav class="tabs" aria-label="岗位技能视图">
      <button type="button" :class="{ active: tab === 'catalog' }" @click="tab = 'catalog'">技能目录</button>
      <button type="button" :class="{ active: tab === 'applications' }" @click="tab = 'applications'">技能申请</button>
      <button type="button" :class="{ active: tab === 'requirements' }" @click="tab = 'requirements'">技能需求</button>
    </nav>

    <section v-if="tab === 'catalog'" class="workspace">
      <aside>
        <h2>岗位与类别</h2>
        <button type="button" :class="{ active: !category && !profileKey }" @click="clearFilters">全部技能</button>
        <button type="button" :class="{ active: category === 'shared' }" @click="selectCategory('shared')"><span>公共</span><em>{{ summary.shared }}</em></button>
        <button type="button" :class="{ active: category === 'audit' }" @click="selectCategory('audit')"><span>审计</span><em>{{ summary.audit }}</em></button>
        <button type="button" :class="{ active: category === 'supervision' }" @click="selectCategory('supervision')"><span>监察</span><em>{{ summary.supervision }}</em></button>
        <h3>岗位装配</h3>
        <button
          v-for="profile in workspace?.profiles || []"
          :key="profile.profileKey"
          type="button"
          :class="{ active: profileKey === profile.profileKey }"
          @click="selectProfile(profile.profileKey)"
        >
          <span>{{ profile.displayName }}</span><em>{{ profile.skillKeys.length }}</em>
        </button>
        <footer>
          <strong>只读目录</strong>
          <span>技能正文来自明鉴发布内容。申请通过后仅记录开通结果，不会改写技能本身。</span>
        </footer>
      </aside>
      <main>
        <div class="toolbar">
          <el-input v-model="query" clearable placeholder="搜索技能名称、编号或说明" style="flex: 1; min-width: 240px" />
        </div>
        <div class="skill-list">
          <button v-for="item in filtered" :key="item.skillKey" type="button" class="skill-row" @click="openSkill(item)">
            <span class="main">
              <strong>{{ item.displayName }}</strong>
              <small>{{ item.skillKey }} · {{ item.categoryLabel }} · {{ item.version }}</small>
              <small>{{ item.description }}</small>
            </span>
            <span class="meta">
              <em>{{ profileLabel(item) }}</em>
              <span class="ui-status" :class="grantClass(item.grantStatus)">{{ item.grantStatusLabel }}</span>
            </span>
          </button>
          <div v-if="!filtered.length" class="empty">没有匹配的岗位技能</div>
        </div>
      </main>
    </section>

    <section v-else-if="tab === 'applications'" class="board">
      <article v-for="item in applications" :key="item.id" class="record">
        <header>
          <div>
            <strong>{{ item.skillName }}</strong>
            <small>{{ item.code }} · {{ item.applicantName }} · {{ formatTime(item.createdAt) }}</small>
          </div>
          <span class="ui-status" :class="statusClass(item.status)">{{ item.statusLabel }}</span>
        </header>
        <p>{{ item.reason }}</p>
        <small v-if="item.reviewNote">审核说明：{{ item.reviewNote }}</small>
        <footer v-if="canReview && item.status === 'pending'">
          <button type="button" @click="reviewApplication(item, 'reject')">驳回</button>
          <button type="button" class="primary" @click="reviewApplication(item, 'approve')">开通</button>
        </footer>
      </article>
      <div v-if="!applications.length" class="empty">还没有技能申请</div>
    </section>

    <section v-else class="board">
      <article v-for="item in requirements" :key="item.id" class="record">
        <header>
          <div>
            <strong>{{ item.title }}</strong>
            <small>{{ item.code }} · {{ item.categoryLabel }} · {{ item.requesterName }} · {{ formatTime(item.createdAt) }}</small>
          </div>
          <span class="ui-status" :class="statusClass(item.status)">{{ item.statusLabel }}</span>
        </header>
        <p>{{ item.description }}</p>
        <small v-if="item.reason">提出原因：{{ item.reason }}</small>
        <small v-if="item.reviewNote">处理说明：{{ item.reviewNote }}</small>
        <footer v-if="canReview && item.status === 'pending'">
          <button type="button" @click="reviewRequirement(item, 'reject')">驳回</button>
          <button type="button" class="primary" @click="reviewRequirement(item, 'accept')">受理</button>
        </footer>
      </article>
      <div v-if="!requirements.length" class="empty">还没有技能需求</div>
    </section>

    <el-drawer v-model="detailOpen" size="560px">
      <template #header>
        <div>
          <small>{{ selected?.skillKey }} · {{ selected?.categoryLabel }} · {{ selected?.version }}</small>
          <h2>{{ selected?.displayName }}</h2>
        </div>
      </template>
      <div v-if="selected" class="detail">
        <p>{{ selected.description }}</p>
        <dl>
          <div><dt>适用岗位</dt><dd>{{ profileLabel(selected) }}</dd></div>
          <div><dt>开通状态</dt><dd>{{ selected.grantStatusLabel }}</dd></div>
        </dl>
        <section>
          <h3>输入字段</h3>
          <ul v-if="selected.inputFields?.length">
            <li v-for="field in selected.inputFields" :key="field.name">{{ field.label || field.name }} · {{ field.required ? '必填' : '按需' }}</li>
          </ul>
          <p v-else>没有字段定义。</p>
        </section>
        <section>
          <h3>输出要求</h3>
          <pre>{{ selected.outputNotes || '无' }}</pre>
        </section>
        <section>
          <h3>安全边界</h3>
          <pre>{{ selected.safetyNotes || '无' }}</pre>
        </section>
        <section>
          <h3>技能正文</h3>
          <pre>{{ selected.body || '' }}</pre>
        </section>
        <p v-if="selected.layout" class="muted">公司版式：{{ selected.layout.label }}。{{ selected.layout.note }}</p>
        <div class="detail-actions">
          <button type="button" class="primary" :disabled="selected.grantStatus !== 'none'" @click="openApply(selected)">
            {{ selected.grantStatus === 'approved' ? '已开通' : selected.grantStatus === 'pending' ? '申请审核中' : '申请该技能' }}
          </button>
        </div>
      </div>
    </el-drawer>

    <el-dialog v-model="applyOpen" title="申请岗位技能" width="520px">
      <form class="editor" @submit.prevent="submitApply">
        <label>技能<input :value="applyTarget?.displayName" readonly /></label>
        <label class="wide">申请原因<textarea v-model="applyReason" rows="4" required placeholder="说明岗位工作为何需要这项技能" /></label>
      </form>
      <template #footer>
        <button type="button" @click="applyOpen = false">取消</button>
        <button type="button" class="primary" @click="submitApply">提交申请</button>
      </template>
    </el-dialog>

    <el-dialog v-model="requirementOpen" title="提交技能需求" width="560px">
      <form class="editor" @submit.prevent="submitRequirement">
        <label>需求名称<input v-model="requirementDraft.title" required /></label>
        <label>类别
          <el-select v-model="requirementDraft.category" style="width:100%">
            <el-option label="公共" value="shared" />
            <el-option label="审计" value="audit" />
            <el-option label="监察" value="supervision" />
          </el-select>
        </label>
        <label>适用岗位
          <el-select v-model="requirementDraft.profileKey" clearable style="width:100%" placeholder="可选">
            <el-option v-for="profile in workspace?.profiles || []" :key="profile.profileKey" :label="profile.displayName" :value="profile.profileKey" />
          </el-select>
        </label>
        <label class="wide">需求说明<textarea v-model="requirementDraft.description" rows="4" required placeholder="说明希望补充的技能、适用场景和预期产出" /></label>
        <label class="wide">提出原因<textarea v-model="requirementDraft.reason" rows="3" placeholder="可选" /></label>
      </form>
      <template #footer>
        <button type="button" @click="requirementOpen = false">取消</button>
        <button type="button" class="primary" @click="submitRequirement">提交需求</button>
      </template>
    </el-dialog>

    <Transition name="toast"><div v-if="toast" class="toast">{{ toast }}</div></Transition>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { authStore } from '@/stores/auth'
import {
  positionSkillApi,
  type PositionSkillApplication,
  type PositionSkillItem,
  type PositionSkillRequirement,
  type PositionSkillWorkspace,
} from '@/api/positionSkills'

const workspace = ref<PositionSkillWorkspace | null>(null)
const applications = ref<PositionSkillApplication[]>([])
const requirements = ref<PositionSkillRequirement[]>([])
const query = ref('')
const category = ref('')
const profileKey = ref('')
const tab = ref<'catalog' | 'applications' | 'requirements'>('catalog')
const selected = ref<PositionSkillItem | null>(null)
const detailOpen = computed({ get: () => Boolean(selected.value), set: value => { if (!value) selected.value = null } })
const applyOpen = ref(false)
const applyTarget = ref<PositionSkillItem | null>(null)
const applyReason = ref('')
const requirementOpen = ref(false)
const requirementDraft = reactive({ title: '', category: 'shared', profileKey: '', description: '', reason: '' })
const toast = ref('')
let timer: number | undefined

const summary = computed(() => workspace.value?.summary || { total: 0, shared: 0, audit: 0, supervision: 0, profiles: 0, myApplications: 0, pendingApplications: 0, requirements: 0 })
const canReview = computed(() => Boolean(workspace.value?.permissions.review) || authStore.can('knowledge:document:publish'))
const filtered = computed(() => {
  const needle = query.value.trim().toLowerCase()
  return (workspace.value?.items || []).filter(item => {
    const haystack = [item.displayName, item.skillKey, item.description, item.categoryLabel].join(' ').toLowerCase()
    return (!needle || haystack.includes(needle))
      && (!category.value || item.category === category.value)
      && (!profileKey.value || (item.applicableProfiles || []).includes(profileKey.value))
  })
})

function notify(message: string) {
  toast.value = message
  window.clearTimeout(timer)
  timer = window.setTimeout(() => { toast.value = '' }, 2500)
}
function formatTime(value: string) {
  return value ? value.replace('T', ' ').slice(0, 16) : '—'
}
function profileLabel(item: PositionSkillItem) {
  const names = (item.profiles || []).map(profile => profile.displayName)
  return names.length ? names.join('、') : '未限定岗位'
}
function grantClass(status?: string) {
  if (status === 'approved') return 'ui-status--success'
  if (status === 'pending') return 'ui-status--warning'
  return ''
}
function statusClass(status: string) {
  if (status === 'approved' || status === 'accepted') return 'ui-status--success'
  if (status === 'rejected') return 'ui-status--danger'
  return 'ui-status--warning'
}
function clearFilters() {
  category.value = ''
  profileKey.value = ''
}
function selectCategory(value: string) {
  category.value = value
  profileKey.value = ''
}
function selectProfile(value: string) {
  profileKey.value = value
  category.value = ''
}
async function load() {
  try {
    workspace.value = (await positionSkillApi.workspace()).data
    applications.value = (await positionSkillApi.applications()).data.items
    requirements.value = (await positionSkillApi.requirements()).data.items
  } catch {
    notify('岗位技能接口暂不可用')
  }
}
async function openSkill(item: PositionSkillItem) {
  try {
    selected.value = (await positionSkillApi.detail(item.skillKey)).data
  } catch {
    selected.value = item
  }
}
function openApply(item: PositionSkillItem) {
  applyTarget.value = item
  applyReason.value = ''
  applyOpen.value = true
}
async function submitApply() {
  if (!applyTarget.value) return
  try {
    await positionSkillApi.apply({ skillKey: applyTarget.value.skillKey, reason: applyReason.value })
    applyOpen.value = false
    selected.value = null
    notify('技能申请已提交')
    await load()
    tab.value = 'applications'
  } catch (error: any) {
    notify(error?.response?.data?.message || error?.message || '技能申请提交失败')
  }
}
function openRequirement() {
  Object.assign(requirementDraft, { title: '', category: 'shared', profileKey: '', description: '', reason: '' })
  requirementOpen.value = true
}
async function submitRequirement() {
  try {
    await positionSkillApi.submitRequirement({ ...requirementDraft })
    requirementOpen.value = false
    notify('技能需求已提交')
    await load()
    tab.value = 'requirements'
  } catch (error: any) {
    notify(error?.response?.data?.message || error?.message || '技能需求提交失败')
  }
}
async function reviewApplication(item: PositionSkillApplication, action: 'approve' | 'reject') {
  const note = action === 'reject' ? window.prompt('请填写驳回说明') || '' : ''
  if (action === 'reject' && note.trim().length < 2) return
  try {
    await positionSkillApi.reviewApplication(item.id, { action, note })
    notify(action === 'approve' ? '技能已开通' : '申请已驳回')
    await load()
  } catch (error: any) {
    notify(error?.response?.data?.message || error?.message || '审核失败')
  }
}
async function reviewRequirement(item: PositionSkillRequirement, action: 'accept' | 'reject') {
  const note = action === 'reject' ? window.prompt('请填写驳回说明') || '' : ''
  if (action === 'reject' && note.trim().length < 2) return
  try {
    await positionSkillApi.reviewRequirement(item.id, { action, note })
    notify(action === 'accept' ? '技能需求已受理' : '技能需求已驳回')
    await load()
  } catch (error: any) {
    notify(error?.response?.data?.message || error?.message || '处理失败')
  }
}

onMounted(load)
</script>

<style scoped>
.skill-page{max-width:1800px;margin:0 auto;padding:28px 30px 50px;color:var(--color-text)}
.hero{display:flex;align-items:flex-end;justify-content:space-between;gap:24px}
.hero p{margin:0;color:var(--linsy-vitality-strong);font-size:12px;font-weight:800;letter-spacing:.15em}
.hero h1{margin:6px 0;color:var(--linsy-immersive-deep);font-size:32px}
.hero span{color:var(--color-text-secondary);font-size:14px}
.hero-actions button,.detail-actions button,.record footer button,.el-dialog button{padding:10px 14px;border:1px solid var(--color-border);border-radius:9px;background:white;cursor:pointer}
.primary{border-color:var(--linsy-immersive)!important;color:white!important;background:var(--linsy-immersive)!important}
.primary:disabled{opacity:.5;cursor:not-allowed}
.source-note{display:flex;align-items:center;gap:12px;margin:18px 0 13px;padding:11px 14px;border:1px solid #cde9e3;border-radius:12px;background:#f1fbf8}
.source-note>span{padding:4px 7px;border-radius:6px;color:#087d6d;font-size:11px;background:#dff7f0}
.source-note p{margin:0;color:var(--color-text-secondary);font-size:12px}
.metrics{display:grid;grid-template-columns:repeat(4,1fr);gap:11px;margin-bottom:13px}
.metrics article{padding:17px;border:1px solid rgba(0,88,109,.08);border-radius:14px;background:white;box-shadow:var(--shadow-card)}
.metrics span,.metrics strong,.metrics small{display:block}
.metrics span{color:var(--color-text-secondary);font-size:12px}
.metrics strong{margin:6px 0;font-size:25px;font-variant-numeric:tabular-nums}
.metrics small{color:var(--color-text-tertiary);font-size:11px}
.tabs{display:flex;gap:8px;margin-bottom:13px}
.tabs button{padding:8px 14px;border:1px solid var(--color-border);border-radius:999px;background:white;cursor:pointer}
.tabs button.active{color:var(--linsy-immersive);font-weight:700;border-color:#b7ddd4;background:var(--linsy-vitality-soft)}
.workspace{display:grid;grid-template-columns:228px 1fr;gap:13px}
.workspace>aside,.workspace>main,.board{border:1px solid rgba(0,88,109,.08);border-radius:16px;background:white;box-shadow:var(--shadow-card)}
.workspace>aside{padding:15px}
.workspace aside h2,.workspace aside h3{margin:0 0 10px;font-size:16px}
.workspace aside h3{margin-top:16px;font-size:13px;color:var(--color-text-secondary)}
.workspace aside button{display:flex;align-items:center;justify-content:space-between;gap:8px;width:100%;padding:8px 10px;border:0;border-radius:8px;color:var(--color-text);text-align:left;background:transparent;cursor:pointer}
.workspace aside button.active{color:var(--linsy-immersive);font-weight:700;background:var(--linsy-vitality-soft)}
.workspace aside em{color:var(--color-text-tertiary);font-size:12px;font-style:normal}
.workspace aside footer{margin-top:20px;padding:12px;border-radius:9px;background:#f4f8f7}
.workspace aside footer strong,.workspace aside footer span{display:block}
.workspace aside footer span{margin-top:5px;color:var(--color-text-tertiary);font-size:10px;line-height:1.6}
.workspace>main,.board{padding:16px}
.toolbar{display:flex;gap:8px;margin-bottom:12px}
.skill-list,.board{display:grid;gap:8px}
.skill-row,.record{width:100%;padding:12px 14px;border:1px solid var(--color-border);border-radius:12px;text-align:left;background:white}
.skill-row{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:12px;align-items:center;cursor:pointer}
.skill-row:hover{border-color:#b7ddd4;background:#f4fbf8}
.skill-row strong,.skill-row small,.record small{display:block}
.skill-row small,.record small,.muted{margin-top:3px;color:var(--color-text-tertiary);font-size:12px;line-height:1.45}
.skill-row .meta{display:flex;flex-wrap:wrap;justify-content:flex-end;gap:6px}
.skill-row .meta em{padding:3px 7px;border-radius:999px;color:#4e6870;font-size:12px;font-style:normal;background:#edf3f2}
.record header,.record footer{display:flex;justify-content:space-between;gap:12px;align-items:flex-start}
.record p{margin:8px 0;line-height:1.7}
.record footer{margin-top:10px;justify-content:flex-end}
.empty{padding:56px 12px;text-align:center;color:var(--color-text-tertiary)}
.detail p,.detail pre{line-height:1.8;white-space:pre-wrap}
.detail dl{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.detail dl div,.detail section{margin-top:12px;padding:12px;border-radius:10px;background:#f5f9f8}
.detail dt{color:var(--color-text-tertiary);font-size:11px}
.detail dd{margin:4px 0 0}
.detail-actions{margin-top:16px}
.editor{display:grid;grid-template-columns:1fr 1fr;gap:13px}
.editor label{font-size:12px}
.editor input,.editor textarea{width:100%;box-sizing:border-box;margin-top:5px;padding:9px;border:1px solid var(--color-border);border-radius:8px}
.editor .wide{grid-column:1/-1}
.toast{position:fixed;z-index:500;right:28px;bottom:28px;padding:12px 15px;border-radius:10px;color:white;background:var(--linsy-immersive-deep)}
@media(max-width:1100px){.metrics{grid-template-columns:1fr 1fr}.workspace{grid-template-columns:1fr}}
@media(max-width:760px){.skill-page{padding:20px 14px}.hero{align-items:flex-start;flex-direction:column}.metrics{grid-template-columns:1fr 1fr}.skill-row{grid-template-columns:1fr}.editor{grid-template-columns:1fr}.editor .wide{grid-column:auto}}
</style>
