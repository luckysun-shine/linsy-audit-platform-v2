<template>
  <section class="ui-stack partner-page">
    <PartnerDemoNotice />
    <section class="partner-stat-grid" style="grid-template-columns:repeat(4,1fr)">
      <article class="ui-card partner-card"><small>合作商库总量</small><strong>{{ summary.totalPartners.toLocaleString('zh-CN') }}</strong></article>
      <article class="ui-card partner-card"><small>工商库匹配成功</small><strong>{{ matched.toLocaleString('zh-CN') }}（{{ summary.alignRate }}%）</strong></article>
      <article class="ui-card partner-card"><small>待人工核对（未匹配）</small><strong>{{ summary.unmatchedCount }}</strong></article>
      <article class="ui-card partner-card"><small>爬虫最近更新</small><strong>{{ summary.crawlerLastSync }}</strong></article>
    </section>
    <article class="ui-card partner-card">
      <h2 class="ui-section-title">三库关键字段完整率</h2>
      <p class="partner-muted">爬虫库容错：缺失字段自动跳过对应规则，不计入风险。最近规则跑批 {{ summary.ruleLastRun }}。</p>
      <div v-for="item in fields" :key="item.label" style="margin-top:14px">
        <div class="ui-toolbar"><span><strong>{{ item.label }}</strong> <small class="partner-muted">{{ item.note }}</small></span><b>{{ item.pct }}%</b></div>
        <div class="partner-bar"><i :style="{ width: `${item.pct}%`, background: item.pct >= 95 ? '#0f8a74' : item.pct >= 80 ? '#00586d' : '#c87b16' }"></i></div>
      </div>
    </article>
    <article class="ui-card partner-card">
      <h2 class="ui-section-title">未匹配清单（演示样本）</h2>
      <table class="partner-table">
        <thead><tr><th>合作商名称</th><th>原因</th><th>建议动作</th></tr></thead>
        <tbody>
          <tr v-for="item in unmatched" :key="item.name">
            <td>{{ item.name }}</td>
            <td>{{ item.reason }}</td>
            <td>{{ item.action }}</td>
          </tr>
        </tbody>
      </table>
    </article>
  </section>
</template>

<script setup lang="ts">
import PartnerDemoNotice from '@/views/supervision/partner/PartnerDemoNotice.vue'
import { partnerQuery } from '@/api/partnerQuery'
import '@/views/supervision/partner/partner.css'

const summary = partnerQuery.summary
const matched = Math.round(summary.totalPartners * summary.alignRate / 100)
const fields = [
  { label: '统一社会信用代码（主键）', pct: 97.4, note: '缺失 131 条（多为早期个体户/境外主体）' },
  { label: '工商登记状态 / 成立日期', pct: 99.1, note: '爬虫覆盖率高' },
  { label: '法定代表人 / 主要股东', pct: 98.2, note: '人物唯一 ID 覆盖 91.5%' },
  { label: '实缴资本（R05 依赖）', pct: 76.8, note: '部分企业年报未公示，R05 自动跳过' },
  { label: '社保参保人数（R05 依赖）', pct: 72.4, note: '部分企业选择不公示，R05 自动跳过' },
  { label: '收款银行账号（R02 依赖）', pct: 99.6, note: '来自公司内部合作商库' },
]
const unmatched = [
  { name: '佛山南海某五金经营部', reason: '缺少统一社会信用代码，名称也无法唯一匹配', action: '进入人工待核对队列' },
  { name: '境外主体 LINSY HOME LLC', reason: '境外注册主体无国内工商快照', action: '标记为境外合作商，规则自动跳过' },
  { name: '东莞厚街个体维修点', reason: '早期个体户仅有名称，爬虫未覆盖', action: '补录信用代码后重跑对齐' },
]
</script>
