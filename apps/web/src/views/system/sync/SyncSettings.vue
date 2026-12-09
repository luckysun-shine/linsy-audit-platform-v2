<template>
  <form class="ui-card sync-card" @submit.prevent="save">
    <header class="sync-head"><div><h2>运行限制</h2><p class="sync-note">这些值对下一次开始的运行生效。</p></div></header>
    <label class="step-row"><span><strong>单表超时</strong><small class="sync-note">5–240 分钟。超时后该表失败，后续步骤不执行。</small></span><span><input v-model.number="form.table_timeout" type="number" min="5" max="240" /> 分钟</span></label>
    <label class="step-row"><span><strong>存储过程超时</strong><small class="sync-note">5–480 分钟。</small></span><span><input v-model.number="form.proc_timeout" type="number" min="5" max="480" /> 分钟</span></label>
    <label class="step-row"><span><strong>每批写入行数</strong><small class="sync-note">100–5000 行。</small></span><span><input v-model.number="form.batch_size" type="number" min="100" max="5000" /> 行</span></label>
    <label class="step-row"><span><strong>错过计划后的补执行宽限</strong><small class="sync-note">0–120 分钟。0 表示错过只记未执行。</small></span><span><input v-model.number="form.grace_minutes" type="number" min="0" max="120" /> 分钟</span></label>
    <p v-if="error" class="sync-result">{{ error }}</p>
    <div class="sync-actions" style="justify-content:flex-end"><button class="sync-btn primary" :disabled="saving">保存设置</button></div>
  </form>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { syncApi } from '@/api/sync'

const form = reactive({ table_timeout: 30, proc_timeout: 60, batch_size: 1000, grace_minutes: 15 })
const error = ref('')
const saving = ref(false)

onMounted(async () => {
  try { Object.assign(form, await syncApi.settings()) }
  catch (err) { error.value = err instanceof Error ? err.message : '设置暂时无法加载' }
})

async function save() {
  saving.value = true
  error.value = ''
  try {
    Object.assign(form, await syncApi.saveSettings({ ...form }))
    ElMessage.success('设置已保存，下一次运行开始后生效')
  } catch (err) {
    error.value = err instanceof Error ? err.message : '保存没有完成'
  } finally {
    saving.value = false
  }
}
</script>
