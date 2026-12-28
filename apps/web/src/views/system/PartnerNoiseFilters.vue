<template>
  <section class="ui-stack partner-page">
    <PartnerDemoNotice />
    <section class="ui-card partner-card">
      <h2 class="ui-section-title">新增去噪白名单</h2>
      <p class="partner-muted">屏蔽园区集群地址、代账电话和公共邮箱，避免把无关公司连成超级节点。</p>
      <div class="partner-filter-bar">
        <el-select v-model="type" style="width: 120px">
          <el-option label="地址" value="地址" />
          <el-option label="电话" value="电话" />
          <el-option label="邮箱" value="邮箱" />
        </el-select>
        <el-input v-model="value" placeholder="输入完整地址 / 电话 / 邮箱..." style="flex:1;min-width:240px" />
        <el-input v-model="reason" placeholder="原因（如：孵化器集群注册）" style="width: 240px" />
        <button class="primary" type="button" @click="add">添加</button>
      </div>
    </section>
    <section class="ui-card">
      <table class="partner-table">
        <thead><tr><th>类型</th><th>特征值</th><th>屏蔽原因</th><th>影响企业数</th><th>添加人 / 日期</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="item in list" :key="item.id">
            <td><span class="partner-tag">{{ item.type }}</span></td>
            <td>{{ item.value }}</td>
            <td>{{ item.reason }}</td>
            <td>{{ item.affected }} 家</td>
            <td>{{ item.addedBy }} · {{ item.date }}</td>
            <td><button class="danger" type="button" @click="remove(item.id)">移除</button></td>
          </tr>
        </tbody>
      </table>
    </section>
    <div v-if="toast" class="partner-notice">{{ toast }}</div>
  </section>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import PartnerDemoNotice from '@/views/supervision/partner/PartnerDemoNotice.vue'
import { partnerQuery } from '@/api/partnerQuery'
import '@/views/supervision/partner/partner.css'

const type = ref('地址')
const value = ref('')
const reason = ref('')
const list = ref(partnerQuery.getNoiseFilters())
const toast = ref('')
let timer: number | undefined

function notify(message: string) {
  toast.value = message
  window.clearTimeout(timer)
  timer = window.setTimeout(() => { toast.value = '' }, 2400)
}
function refresh() { list.value = partnerQuery.getNoiseFilters() }
function add() {
  if (!value.value.trim()) return notify('请输入要去噪的地址/电话/邮箱')
  partnerQuery.addNoiseFilter({ type: type.value, value: value.value.trim(), reason: reason.value.trim() })
  value.value = ''
  reason.value = ''
  refresh()
  notify('已加入去噪白名单（演示状态）')
}
function remove(id: string) {
  partnerQuery.removeNoiseFilter(id)
  refresh()
  notify('已移除去噪条目（演示状态）')
}
</script>
