<template>
  <section class="sync-grid">
    <form class="ui-card sync-card sync-form" @submit.prevent="save('oracle')">
      <header class="sync-head">
        <div><h2>生产 Oracle</h2><p class="sync-note">只读。失效时间一到，抽取不再发起。不保存堡垒机网站密码。</p></div>
        <span class="ui-status" :class="syncStatusTone(oracle.status)">{{ oracle.status || '未配置' }}</span>
      </header>
      <label class="sync-wide">连接名称<input v-model="oracle.name" /></label>
      <label class="sync-wide">JumpServer 网站地址（仅备忘）<input v-model="oracle.jumpserver_url" /></label>
      <label>主机<input v-model="oracle.host" required /></label>
      <label>端口<input v-model="oracle.port" required /></label>
      <label>标识类型
        <el-select v-model="oracle.ident_type" filterable style="width:100%"><el-option label="服务名" value="service" /><el-option label="SID" value="sid" /></el-select>
      </label>
      <label>服务名或 SID<input v-model="oracle.service_name" required /></label>
      <label>用户名<input v-model="oracle.username" required /></label>
      <label>密码<input v-model="oracle.password" type="password" :placeholder="oracle.password_set ? '已保存，留空表示不修改' : ''" /></label>
      <label>失效时间<input v-model="oracle.expire_at" type="datetime-local" required /></label>
      <label>备注<input v-model="oracle.note" /></label>
      <label class="sync-wide">JDBC 驱动
        <small>留空时使用本机 DBeaver 的 ojdbc。这条连接和 DBeaver 一样走 JDBC。</small>
        <input v-model="oracle.client_lib" placeholder="留空即可，或填写 ojdbc.jar 的完整路径" />
      </label>
      <p v-if="oracle.message" class="sync-result" :class="syncStatusTone(oracle.ok ? '成功' : '失败')">{{ oracle.message }}</p>
      <div class="sync-actions">
        <button class="sync-btn" type="button" :disabled="oracle.testing" @click="test('oracle')">{{ oracle.testing ? '正在测试' : '测试连接' }}</button>
        <button class="sync-btn primary" :disabled="oracle.saving">保存凭证</button>
      </div>
    </form>
    <form class="ui-card sync-card sync-form" @submit.prevent="save('mysql')">
      <header class="sync-head">
        <div><h2>本地 MySQL</h2><p class="sync-note">暂存表和存储过程都走这条连接。</p></div>
        <span class="ui-status" :class="syncStatusTone(mysql.status)">{{ mysql.status || '未配置' }}</span>
      </header>
      <label>主机<input v-model="mysql.host" required /></label>
      <label>端口<input v-model="mysql.port" required /></label>
      <label>用户名<input v-model="mysql.username" required /></label>
      <label>密码<input v-model="mysql.password" type="password" :placeholder="mysql.password_set ? '已保存，留空表示不修改' : ''" /></label>
      <label class="sync-wide">默认数据库<input v-model="mysql.service_name" /></label>
      <p v-if="mysql.message" class="sync-result">{{ mysql.message }}</p>
      <div class="sync-actions">
        <button class="sync-btn" type="button" :disabled="mysql.testing" @click="test('mysql')">{{ mysql.testing ? '正在测试' : '测试连接' }}</button>
        <button class="sync-btn primary" :disabled="mysql.saving">保存连接</button>
      </div>
    </form>
  </section>
</template>

<script setup lang="ts">
import { onMounted, reactive } from 'vue'
import { ElMessage } from 'element-plus'
import { syncApi, syncStatusTone } from '@/api/sync'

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
  ok: boolean
  testing: boolean
  saving: boolean
}

function blank(kind: 'oracle' | 'mysql'): FormState {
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
    ok: false,
    testing: false,
    saving: false,
  }
}

const oracle = reactive(blank('oracle'))
const mysql = reactive(blank('mysql'))

function fill(target: FormState, source: Record<string, unknown> | null) {
  if (!source) return
  target.name = String(source.name || target.name)
  target.host = String(source.host || '')
  target.port = String(source.port || target.port)
  target.ident_type = String(source.ident_type || 'service')
  target.service_name = String(source.service_name || target.service_name)
  target.username = String(source.username || target.username)
  target.expire_at = String(source.expire_at || '').slice(0, 16)
  target.jumpserver_url = String(source.jumpserver_url || '')
  target.note = String(source.note || '')
  target.client_lib = String(source.client_lib || '')
  target.password_set = Boolean(source.password_set)
  target.status = String(source.status || '')
  target.password = ''
}

function payload(form: FormState) {
  const body: Record<string, unknown> = { ...form }
  delete body.password_set
  delete body.status
  delete body.message
  delete body.ok
  delete body.testing
  delete body.saving
  if (!form.password) delete body.password
  return body
}

async function load() {
  const data = await syncApi.connections()
  fill(oracle, data.oracle as Record<string, unknown> | null)
  fill(mysql, data.mysql as Record<string, unknown> | null)
}

async function test(kind: 'oracle' | 'mysql') {
  const form = kind === 'oracle' ? oracle : mysql
  form.testing = true
  form.message = kind === 'oracle' ? '正在确认只读会话' : '正在登录本地库'
  try {
    const result = await syncApi.testConnection(kind, payload(form))
    form.ok = result.ok
    form.message = result.message
  } catch (err) {
    form.ok = false
    form.message = err instanceof Error ? err.message : '测试没有完成'
  } finally {
    form.testing = false
  }
}

async function save(kind: 'oracle' | 'mysql') {
  const form = kind === 'oracle' ? oracle : mysql
  form.saving = true
  try {
    await syncApi.saveConnection(kind, payload(form))
    ElMessage.success(kind === 'oracle' ? 'Oracle 凭证已保存' : 'MySQL 连接已保存')
    await load()
  } catch (err) {
    form.ok = false
    form.message = err instanceof Error ? err.message : '保存没有完成'
  } finally {
    form.saving = false
  }
}

onMounted(() => load().catch(err => { oracle.message = err instanceof Error ? err.message : '连接信息暂时无法加载' }))
</script>
