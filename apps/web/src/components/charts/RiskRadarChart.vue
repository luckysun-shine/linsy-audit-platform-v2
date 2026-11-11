<template>
  <div class="risk-radar">
    <div class="radar-stage">
      <svg viewBox="0 0 380 292" role="img" :aria-label="`${seriesName}风险雷达图`">
        <defs>
          <linearGradient :id="fillId" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0" stop-color="#00586d" stop-opacity=".34" />
            <stop offset="1" stop-color="#3aefd0" stop-opacity=".18" />
          </linearGradient>
          <filter :id="shadowId" x="-30%" y="-30%" width="160%" height="160%">
            <feDropShadow dx="0" dy="4" stdDeviation="5" flood-color="#00586d" flood-opacity=".16" />
          </filter>
        </defs>

        <g class="radar-grid">
          <polygon v-for="level in 4" :key="level" :points="gridPoints(level / 4)" />
          <line v-for="(_, index) in indicators" :key="index" :x1="center.x" :y1="center.y" :x2="pointAt(index, 1).x" :y2="pointAt(index, 1).y" />
        </g>

        <polygon v-if="comparison.length" class="comparison-area" :points="valuePoints(comparison)" />
        <polygon class="current-area" :points="valuePoints(values)" :fill="`url(#${fillId})`" :filter="`url(#${shadowId})`" />

        <g class="radar-points">
          <circle
            v-for="(item,index) in indicators"
            :key="item.label"
            :class="{ active: selectedIndex === index }"
            :cx="valuePoint(index).x"
            :cy="valuePoint(index).y"
            :r="selectedIndex === index ? 5.5 : 4"
            @click="selectedIndex=index"
          />
        </g>

        <g class="radar-labels">
          <g
            v-for="(item,index) in indicators"
            :key="item.label"
            :class="{ active: selectedIndex === index }"
            role="button"
            tabindex="0"
            @click="selectedIndex=index"
            @keydown.enter="selectedIndex=index"
          >
            <text :x="labelPoint(index).x" :y="labelPoint(index).y" :text-anchor="anchor(index)">{{ item.label }}</text>
            <text class="score" :x="labelPoint(index).x" :y="labelPoint(index).y + 15" :text-anchor="anchor(index)">{{ item.score }}</text>
          </g>
        </g>

        <g class="radar-center">
          <circle :cx="center.x" :cy="center.y" r="31" />
          <text :x="center.x" :y="center.y - 2" text-anchor="middle">{{ average }}</text>
          <text :x="center.x" :y="center.y + 14" text-anchor="middle">综合风险值</text>
        </g>
      </svg>
      <div class="chart-legend">
        <span><i class="current"></i>{{ seriesName }}</span>
        <span v-if="comparison.length"><i class="compare"></i>{{ comparisonName }}</span>
        <em>数值越高，关注度越高</em>
      </div>
    </div>

    <aside class="radar-insight">
      <small>当前维度解读</small>
      <div class="insight-title">
        <span :class="riskTone(active.score)">{{ active.label }}</span>
        <strong>{{ active.score }}</strong>
      </div>
      <p>{{ active.note || '点击雷达图维度查看对应风险信息。' }}</p>
      <div class="risk-scale">
        <i></i><i></i><i></i>
        <span :style="{ left: `${Math.min(96, Math.max(2, active.score))}%` }"></span>
      </div>
      <div class="scale-labels"><span>低风险</span><span>中风险</span><span>高风险</span></div>
      <button type="button" @click="$emit('drilldown', active.label)">查看{{ active.label }}明细 <b>→</b></button>
    </aside>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'

export interface RadarIndicator {
  label: string
  score: number
  note?: string
}

const props = withDefaults(defineProps<{
  indicators: RadarIndicator[]
  comparison?: number[]
  seriesName?: string
  comparisonName?: string
}>(), {
  comparison: () => [],
  seriesName: '当前风险',
  comparisonName: '上期基线'
})

defineEmits<{ drilldown: [label: string] }>()

const selectedIndex = ref(0)
const center = { x: 190, y: 136 }
const radius = 88
const fillId = `radar-fill-${Math.random().toString(36).slice(2)}`
const shadowId = `radar-shadow-${Math.random().toString(36).slice(2)}`
const values = computed(() => props.indicators.map(item => item.score))
const average = computed(() => Math.round(values.value.reduce((sum, value) => sum + value, 0) / Math.max(values.value.length, 1)))
const active = computed(() => props.indicators[selectedIndex.value] || { label: '暂无数据', score: 0, note: '' })

watch(() => props.indicators, () => { selectedIndex.value = 0 })

const angle = (index: number) => -Math.PI / 2 + Math.PI * 2 * index / Math.max(props.indicators.length, 1)
const pointAt = (index: number, ratio: number) => ({
  x: center.x + Math.cos(angle(index)) * radius * ratio,
  y: center.y + Math.sin(angle(index)) * radius * ratio
})
const valuePoint = (index: number) => pointAt(index, Math.max(0, Math.min(100, values.value[index] || 0)) / 100)
const gridPoints = (ratio: number) => props.indicators.map((_, index) => {
  const point = pointAt(index, ratio)
  return `${point.x},${point.y}`
}).join(' ')
const valuePoints = (list: number[]) => props.indicators.map((_, index) => {
  const point = pointAt(index, Math.max(0, Math.min(100, list[index] || 0)) / 100)
  return `${point.x},${point.y}`
}).join(' ')
const labelPoint = (index: number) => {
  const point = pointAt(index, 1.25)
  return { x: point.x, y: point.y + (Math.sin(angle(index)) > .7 ? 4 : 0) }
}
const anchor = (index: number) => {
  const cosine = Math.cos(angle(index))
  return cosine > .25 ? 'start' : cosine < -.25 ? 'end' : 'middle'
}
const riskTone = (score: number) => score >= 75 ? 'high' : score >= 50 ? 'medium' : 'low'
</script>

<style scoped>
.risk-radar{display:grid;grid-template-columns:minmax(350px,1.2fr) minmax(195px,.7fr);align-items:center;gap:18px;margin-top:10px}.radar-stage{min-width:0}.radar-stage svg{display:block;width:100%;height:292px;overflow:visible}.radar-grid polygon{fill:rgba(0,88,109,.018);stroke:#dce9e7;stroke-width:1}.radar-grid polygon:nth-child(even){fill:rgba(58,239,208,.035)}.radar-grid line{stroke:#e2ecea;stroke-width:1}.comparison-area{fill:rgba(143,129,193,.08);stroke:#8f81c1;stroke-width:1.5;stroke-dasharray:4 4}.current-area{stroke:#007d88;stroke-width:2.5;stroke-linejoin:round}.radar-points circle{cursor:pointer;fill:#3aefd0;stroke:white;stroke-width:2;transition:.18s}.radar-points circle.active{fill:#00586d;stroke:#b9fff3}.radar-labels g{cursor:pointer;outline:none}.radar-labels text{fill:#647b7f;font-size:12px;font-weight:650;transition:.18s}.radar-labels .score{fill:#829698;font-size:11px;font-weight:750}.radar-labels g.active text{fill:#00586d}.radar-labels g.active .score{fill:#00a996}.radar-center circle{fill:white;stroke:#d9e9e6;stroke-width:1.5}.radar-center text:first-of-type{fill:#00586d;font-size:21px;font-weight:800}.radar-center text:last-of-type{fill:#71888b;font-size:11px}.chart-legend{display:flex;align-items:center;justify-content:center;gap:14px;margin-top:-6px;color:#647b7f;font-size:11px}.chart-legend span{display:flex;align-items:center;gap:5px}.chart-legend i{width:16px;height:3px;border-radius:3px}.chart-legend .current{background:#007d88}.chart-legend .compare{height:0;border-top:2px dashed #8f81c1}.chart-legend em{color:#879a9c;font-size:11px;font-style:normal}.radar-insight{padding:18px;border:1px solid #e2eeec;border-radius:13px;background:linear-gradient(145deg,#f8fcfb,#f1f8f6)}.radar-insight>small{color:#71888b;font-size:11px;letter-spacing:.06em}.insight-title{display:flex;align-items:center;justify-content:space-between;margin-top:10px}.insight-title span{padding:5px 8px;border-radius:6px;font-size:12px;font-weight:700}.insight-title span.high{color:#c95559;background:#ffeaec}.insight-title span.medium{color:#b46e18;background:#fff1df}.insight-title span.low{color:#108b76;background:#e2f8f2}.insight-title strong{color:#00586d;font-size:27px}.radar-insight p{min-height:60px;margin:13px 0;color:#536f75;font-size:12px;line-height:1.65}.risk-scale{position:relative;display:grid;grid-template-columns:45fr 30fr 25fr;gap:2px;height:7px}.risk-scale i{border-radius:4px}.risk-scale i:nth-child(1){background:#79d5c4}.risk-scale i:nth-child(2){background:#efbc69}.risk-scale i:nth-child(3){background:#df7478}.risk-scale span{position:absolute;top:-3px;width:2px;height:13px;border-radius:2px;background:#183f47;transform:translateX(-1px)}.scale-labels{display:flex;justify-content:space-between;margin-top:6px;color:#7f9396;font-size:11px}.radar-insight button{width:100%;min-height:38px;margin-top:16px;padding:9px;border:0;border-radius:8px;color:#00586d;font-size:12px;font-weight:700;background:#dff5f0}.radar-insight button b{margin-left:4px}@media(max-width:900px){.risk-radar{grid-template-columns:1fr}.radar-insight{margin-top:-4px}.radar-stage svg{height:280px}}@media(max-width:520px){.risk-radar{grid-template-columns:minmax(0,1fr)}.radar-stage svg{height:245px}.chart-legend em{display:none}}
</style>
