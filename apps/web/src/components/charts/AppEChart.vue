<template>
  <div ref="containerRef" class="app-echart" :style="{ height: normalizedHeight }"></div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts/core'
import { BarChart, GraphChart, LineChart, PieChart, RadarChart, ScatterChart } from 'echarts/charts'
import { GraphicComponent, GridComponent, LegendComponent, MarkAreaComponent, MarkLineComponent, TooltipComponent } from 'echarts/components'
import { LabelLayout } from 'echarts/features'
import { CanvasRenderer } from 'echarts/renderers'
import type { ECElementEvent, ECharts, EChartsCoreOption } from 'echarts/core'

echarts.use([
  BarChart,
  GraphChart,
  LineChart,
  PieChart,
  RadarChart,
  ScatterChart,
  GraphicComponent,
  GridComponent,
  LegendComponent,
  MarkAreaComponent,
  MarkLineComponent,
  TooltipComponent,
  LabelLayout,
  CanvasRenderer,
])

const props = withDefaults(
  defineProps<{
    option: EChartsCoreOption
    height?: string | number
  }>(),
  {
    height: 260,
  },
)

const emit = defineEmits<{
  chartClick: [params: ECElementEvent]
}>()

const containerRef = ref<HTMLElement | null>(null)
let chart: ECharts | null = null
let resizeObserver: ResizeObserver | null = null

const normalizedHeight = computed(() =>
  typeof props.height === 'number' ? `${props.height}px` : props.height,
)

function categoryNameFromPixel(offsetX: number, offsetY: number) {
  if (!chart) return ''
  const option = chart.getOption() as {
    xAxis?: Array<{ type?: string; data?: unknown[] }>
    yAxis?: Array<{ type?: string; data?: unknown[] }>
  }
  const point: [number, number] = [offsetX, offsetY]
  if (!chart.containPixel({ gridIndex: 0 }, point)) return ''
  const yAxis = option.yAxis?.[0]
  if (yAxis?.type === 'category' && Array.isArray(yAxis.data)) {
    const index = Math.round(Number(chart.convertFromPixel({ yAxisIndex: 0 }, offsetY)))
    const name = yAxis.data[index]
    return name == null ? '' : String(name)
  }
  const xAxis = option.xAxis?.[0]
  if (xAxis?.type === 'category' && Array.isArray(xAxis.data)) {
    const index = Math.round(Number(chart.convertFromPixel({ xAxisIndex: 0 }, offsetX)))
    const name = xAxis.data[index]
    return name == null ? '' : String(name)
  }
  return ''
}

function renderChart() {
  if (!containerRef.value) return
  if (!chart) {
    chart = echarts.init(containerRef.value, undefined, { renderer: 'canvas' })
    chart.on('click', (params: ECElementEvent) => {
      emit('chartClick', params)
    })
    chart.getZr().on('click', (event: { target?: unknown; offsetX: number; offsetY: number }) => {
      if (event.target) return
      const name = categoryNameFromPixel(event.offsetX, event.offsetY)
      if (name) emit('chartClick', { name } as ECElementEvent)
    })
  }
  chart.setOption(props.option, { notMerge: true })
}

watch(
  () => props.option,
  () => {
    renderChart()
  },
  { deep: true },
)

onMounted(() => {
  renderChart()
  if (typeof ResizeObserver !== 'undefined' && containerRef.value) {
    resizeObserver = new ResizeObserver(() => {
      chart?.resize()
    })
    resizeObserver.observe(containerRef.value)
  }
})

onBeforeUnmount(() => {
  resizeObserver?.disconnect()
  resizeObserver = null
  chart?.dispose()
  chart = null
})
</script>

<style scoped>
.app-echart {
  width: 100%;
  min-width: 0;
}
</style>
