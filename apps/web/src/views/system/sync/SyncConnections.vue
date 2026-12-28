<template>
  <div class="ui-stack">
    <div v-if="loadError" class="sync-alert is-danger">
      <span>{{ loadError }}</span><button class="sync-link" type="button" @click="load">重试</button>
    </div>
    <section class="sync-grid sync-conn">
      <form class="ui-card sync-card sync-form" novalidate @submit.prevent="save('oracle')">
        <header class="sync-head">
          <div><h2>生产 Oracle</h2><p class="sync-note">只读访问。凭证失效后不再发起抽取，平台不保存堡垒机网站密码。</p></div>
          <span class="ui-status" :class="syncStatusTone(oracle.status)">{{ oracle.status || '未配置' }}</span>
        </header>
        <div class="sync-fields">
          <label class="sync-field"><span>连接名称</span><input v-model="oracle.name" class="sync-input" /></label>
          <label class="sync-field"><span>JumpServer 网站地址（仅备忘）</span><input v-model="oracle.jumpserver_url" class="sync-input" placeholder="https://" /></label>
          <label class="sync-field"><span>主机 <i>*</i></span><input v-model.trim="oracle.host" class="sync-input" placeholder="jumpserver.example.com" /></label>
          <label class="sync-field"><span>端口 <i>*</i></span><input v-model.trim="oracle.port" class="sync-input" inputmode="numeric" placeholder="1521" /></label>
          <div class="sync-field"><span>标识类型</span>
            <div class="sync-seg fill">
              <button type="button" :class="{ active: oracle.ident_type === 'service' }" @click="oracle.ident_type = 'service'">服务名</button>
              <button type="button" :class="{ active: oracle.ident_type === 'sid' }" @click="oracle.ident_type = 'sid'">SID</button>
            </div>
          </div>
          <label class="sync-field"><span>{{ oracle.ident_type === 'sid' ? 'SID' : '服务名' }} <i>*</i></span><input v-model.trim="oracle.service_name" class="sync-input" /></label>
          <label class="sync-field"><span>用户名 <i>*</i></span><input v-model.trim="oracle.username" class="sync-input" autocomplete="off" /></label>
          <label class="sync-field"><span>密码 <i v-if="!oracle.password_set">*</i></span><input v-model="oracle.password" class="sync-input" type="password" autocomplete="new-password" :placeholder="oracle.password_set ? '已保存，留空表示不修改' : ''" /></label>
          <div class="sync-field span-2">
            <span>失效时间 <i>*</i></span>
            <div class="sync-inline">
              <input v-model="oracle.expire_at" class="sync-input" type="datetime-local" aria-label="失效时间" />
              <button v-for="item in quickExpiry" :key="item.hours" class="sync-btn" type="button" @click="oracle.expire_at = expiryAfter(item.hours)">{{ item.label }}</button>
            </div>
          </div>
          <label class="sync-field span-2"><span>备注</span><input v-model="oracle.note" class="sync-input" /></label>
        </div>

        <div class="driver-box" :class="{ 'is-danger': runtime?.error }">
          <div class="driver-box__head">
            <strong>JDBC 驱动</strong>
            <button class="sync-link" type="button" @click="loadRuntime">重新检测</button>
          </div>
          <template v-if="runtime">
            <p v-if="runtime.error" class="is-danger">{{ runtime.error }}</p>
            <template v-else>
              <p><span class="sync-mono">{{ runtime.driver }}</span> <span class="sync-tag">{{ runtime.driver_source }}</span></p>
              <p v-if="runtime.driver_fallback" class="is-warn">填写的驱动路径在当前环境不存在，已自动改用上面的驱动。</p>
              <p class="sync-note">连接时区 {{ runtime.timezone }}{{ runtime.container ? ' · Docker 容器运行' : '' }}</p>
            </template>
          </template>
          <p v-else class="sync-note">正在检测驱动…</p>
          <details :open="Boolean(oracle.client_lib)">
            <summary>手动指定驱动路径</summary>
            <input v-model.trim="oracle.client_lib" class="sync-input sync-mono" placeholder="留空则自动查找 DBeaver 的 ojdbc 驱动" aria-label="JDBC 驱动路径" @change="loadRuntime" />
          </details>
        </div>

        <p v-if="oracle.message" class="sync-alert" :class="tone(oracle)">{{ oracle.message }}</p>
        <div class="sync-actions end">
          <button class="sync-btn" type="button" :disabled="oracle.testing || oracle.saving" @click="test('oracle')">{{ oracle.testing ? '正在测试…' : '测试连接' }}</button>
          <button class="sync-btn primary" type="submit" :disabled="oracle.saving || oracle.testing">{{ oracle.saving ? '正在保存…' : '保存并测试' }}</button>
        </div>
      </form>

      <form class="ui-card sync-card sync-form" novalidate @submit.prevent="save('mysql')">
        <header class="sync-head">
          <div><h2>本地 MySQL</h2><p class="sync-note">暂存表和存储过程都走这条连接。</p></div>
          <span class="ui-status" :class="syncStatusTone(mysql.status)">{{ mysql.status || '未配置' }}</span>
        </header>
        <div class="sync-fields">
          <label class="sync-field"><span>主机 <i>*</i></span><input v-model.trim="mysql.host" class="sync-input" /></label>
          <label class="sync-field"><span>端口 <i>*</i></span><input v-model.trim="mysql.port" class="sync-input" inputmode="numeric" /></label>
          <label class="sync-field"><span>用户名 <i>*</i></span><input v-model.trim="mysql.username" class="sync-input" autocomplete="off" /></label>
          <label class="sync-field"><span>密码 <i v-if="!mysql.password_set">*</i></span><input v-model="mysql.password" class="sync-input" type="password" autocomplete="new-password" :placeholder="mysql.password_set ? '已保存，留空表示不修改' : ''" /></label>
          <label class="sync-field span-2"><span>默认数据库</span><input v-model.trim="mysql.service_name" class="sync-input" placeholder="新建抽取程序时默认使用这个库" /></label>
        </div>
        <p v-if="runtime?.container && isLoopback" class="sync-alert is-warn">
          <span>Docker 容器里的 {{ mysql.host }} 指向容器自身。连接宿主机 MySQL 请使用 host.docker.internal。</span>
          <button class="sync-link" type="button" @click="mysql.host = 'host.docker.internal'">替换</button>
        </p>
        <p v-if="mysql.message" class="sync-alert" :class="tone(mysql)">{{ mysql.message }}</p>
        <div class="sync-actions end">
          <button class="sync-btn" type="button" :disabled="mysql.testing || mysql.saving" @click="test('mysql')">{{ mysql.testing ? '正在测试…' : '测试连接' }}</button>
          <button class="sync-btn primary" type="submit" :disabled="mysql.saving || mysql.testing">{{ mysql.saving ? '正在保存…' : '保存并测试' }}</button>
        </div>
      </form>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { syncApi, syncError, syncStatusTone, syncTime, type SyncConnection, type SyncRuntime } from '@/api/sync'

type Kind = 'oracle' | 'mysql'
interface FormState {
  name: string
  host: string
  port: string
  ident_type: string
  service_name: string
  username: string
  password: string
  expire_at: string
  jumpserver_url: string
  note: string
  client_lib: string
  password_set: boolean
  status: string
  message: string
  ok: boolean | null
  testing: boolean
  saving: boolean
}

function blank(kind: Kind): FormState {
  return {
    name: kind === 'oracle' ? '生产 Oracle' : '本地 MySQL',
    host: kind === 'mysql' ? '127.0.0.1' : '',
    port: kind === 'mysql' ? '3306' : '',
    ident_type: 'service',
    service_name: kind === 'mysql' ? 'sj_stg' : '',
    username: kind === 'mysql' ? 'root' : '',
    password: '',
    expire_at: '',
    jumpserver_url: '',
    note: '',
    client_lib: '',
    password_set: false,
    status: '',
    message: '',
    ok: null,
    testing: false,
    saving: false,
  }
}

const oracle = reactive(blank('oracle'))
const mysql = reactive(blank('mysql'))
const runtime = ref<SyncRuntime | null>(null)
const loadError = ref('')
const quickExpiry = [{ hours: 8, label: '8 小时' }, { hours: 24, label: '1 天' }, { hours: 168, label: '7 天' }]
const isLoopback = computed(() => ['127.0.0.1', 'localhost', '::1'].includes(mysql.host.toLowerCase()))
const tone = (form: FormState) => form.ok === null ? '' : form.ok ? 'is-success' : 'is-danger'

function expiryAfter(hours: number) {
  const date = new Date(Date.now() + hours * 3600_000)
  const pad = (value: number) => String(value).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`
}

function fill(target: FormState, source: SyncConnection | null) {
  if (!source) return
  target.name = source.name || target.name
  target.host = source.host || ''
  target.port = String(source.port || target.port)
  target.ident_type = source.ident_type || 'service'
  target.service_name = source.service_name || ''
  target.username = source.username || ''
  target.expire_at = String(source.expire_at || '').slice(0, 16)
  target.jumpserver_url = source.jumpserver_url || ''
  target.note = source.note || ''
  target.client_lib = source.client_lib || ''
  target.password_set = Boolean(source.password_set)
  target.status = source.status || ''
  target.password = ''
  if (source.last_test_message) {
    target.ok = Boolean(source.last_test_ok)
    target.message = `${syncTime(source.last_test_at)} 测试：${source.last_test_message}`
  }
}

function payload(form: FormState) {
  const { name, host, port, ident_type, service_name, username, expire_at, jumpserver_url, note, client_lib } = form
  const body: Record<string, unknown> = { name, host, port, ident_type, service_name, username, expire_at, jumpserver_url, note, client_lib }
  if (form.password) body.password = form.password
  return body
}

function validate(kind: Kind, form: FormState, saving: boolean) {
  if (!form.host || !form.port || !form.username) return '主机、端口和用户名都要填写'
  const port = Number(form.port)
  if (!Number.isInteger(port) || port < 1 || port > 65535) return '端口需要是 1 到 65535 的整数'
  if (kind === 'oracle' && !form.service_name) return '请填写服务名或 SID'
  if (!form.password && !form.password_set) return '请填写密码'
  if (saving && kind === 'oracle') {
    if (!form.expire_at) return '请填写失效时间'
    if (new Date(form.expire_at).getTime() <= Date.now()) return '失效时间需要晚于当前时间'
  }
  return ''
}

async function loadRuntime() {
  try { runtime.value = await syncApi.runtime(oracle.client_lib) }
  catch { runtime.value = null }
}

async function load() {
  loadError.value = ''
  try {
    const data = await syncApi.connections()
    fill(oracle, data.oracle)
    fill(mysql, data.mysql)
    await loadRuntime()
    if (!data.mysql && runtime.value?.container) mysql.host = 'host.docker.internal'
  } catch (err) {
    loadError.value = syncError(err, '连接信息暂时无法加载')
  }
}

async function refreshStatus(kind: Kind) {
  const data = await syncApi.connections().catch(() => null)
  const source = data?.[kind]
  if (source) (kind === 'oracle' ? oracle : mysql).status = source.status || ''
}

async function test(kind: Kind) {
  const form = kind === 'oracle' ? oracle : mysql
  const issue = validate(kind, form, false)
  if (issue) { form.ok = false; form.message = issue; return }
  form.testing = true
  form.ok = null
  form.message = kind === 'oracle' ? '正在连接 Oracle，请稍候…' : '正在连接 MySQL…'
  try {
    const result = await syncApi.testConnection(kind, payload(form))
    form.ok = result.ok
    form.message = result.message
    await refreshStatus(kind)
  } catch (err) {
    form.ok = false
    form.message = syncError(err, '测试没有完成')
  } finally {
    form.testing = false
  }
}

async function save(kind: Kind) {
  const form = kind === 'oracle' ? oracle : mysql
  const issue = validate(kind, form, true)
  if (issue) { form.ok = false; form.message = issue; return }
  form.saving = true
  try {
    const saved = await syncApi.saveConnection(kind, payload(form))
    fill(form, saved)
    ElMessage.success(kind === 'oracle' ? 'Oracle 凭证已保存' : 'MySQL 连接已保存')
  } catch (err) {
    form.ok = false
    form.message = syncError(err, '保存没有完成')
    return
  } finally {
    form.saving = false
  }
  if (kind === 'oracle') loadRuntime()
  await test(kind)
}

onMounted(load)
</script>
