<template>
  <section class="ui-stack partner-page">
    <PartnerDemoNotice />
    <section class="ui-card">
      <div class="partner-table-wrap">
        <table class="partner-table">
          <thead>
            <tr><th>编码</th><th>类别</th><th>规则名称</th><th>触发条件说明</th><th>当前阈值</th><th>等级</th><th>权重</th><th>当前命中</th><th>启用</th></tr>
          </thead>
          <tbody>
            <tr v-for="item in rules" :key="item.code" :style="{ opacity: item.enabled ? 1 : 0.55 }">
              <td>{{ item.code }}</td>
              <td><span class="partner-tag">{{ item.cat }}</span></td>
              <td><strong>{{ item.name }}</strong></td>
              <td class="partner-muted">{{ item.paramDesc }}</td>
              <td>{{ item.threshold }}</td>
              <td><span class="ui-status" :class="`ui-status--${riskTone(item.level)}`">{{ item.level }}</span></td>
              <td>{{ item.weight }}</td>
              <td>{{ item.hits }} 家</td>
              <td><button type="button" @click="toggle(item.code, item.enabled)">{{ item.enabled ? '停用' : '启用' }}</button></td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </section>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import PartnerDemoNotice from '@/views/supervision/partner/PartnerDemoNotice.vue'
import { partnerQuery, riskTone } from '@/api/partnerQuery'
import { notifyMessage } from '@/utils/feedback'
import '@/views/supervision/partner/partner.css'

const tick = ref(0)
const rules = ref(partnerQuery.getRules())

function refresh() {
  tick.value += 1
  rules.value = partnerQuery.getRules()
}
function toggle(code: string, enabled: boolean) {
  partnerQuery.updateRule(code, { enabled: !enabled })
  refresh()
  notifyMessage(`规则 ${code} 已${!enabled ? '启用' : '停用'}`)
}
</script>
