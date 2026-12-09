<template>
  <div class="app-skeleton" :class="`variant-${variant}`" aria-busy="true" aria-label="正在加载内容">
    <template v-if="variant === 'kpi'">
      <div v-for="n in count" :key="n" class="sk-card">
        <div class="sk-line sk-w-40 sk-sm"></div>
        <div class="sk-line sk-w-60 sk-lg"></div>
        <div class="sk-line sk-w-75 sk-xs"></div>
      </div>
    </template>

    <template v-else-if="variant === 'table'">
      <div class="sk-table-box">
        <div class="sk-table-head">
          <div v-for="n in 5" :key="n" class="sk-line sk-sm"></div>
        </div>
        <div v-for="row in rows" :key="row" class="sk-table-row">
          <div class="sk-line sk-w-20"></div>
          <div class="sk-line sk-w-35"></div>
          <div class="sk-line sk-w-15"></div>
          <div class="sk-line sk-w-15"></div>
          <div class="sk-line sk-w-10"></div>
        </div>
      </div>
    </template>

    <template v-else-if="variant === 'cards'">
      <div v-for="n in count" :key="n" class="sk-card sk-card-tall">
        <div class="sk-row-between">
          <div class="sk-circle"></div>
          <div class="sk-line sk-w-25 sk-sm"></div>
        </div>
        <div class="sk-line sk-w-75"></div>
        <div class="sk-line sk-w-90 sk-sm"></div>
        <div class="sk-line sk-w-50 sk-sm"></div>
      </div>
    </template>

    <template v-else>
      <div class="sk-card sk-detail">
        <div class="sk-line sk-w-30 sk-sm"></div>
        <div class="sk-line sk-w-60 sk-lg"></div>
        <div class="sk-line sk-w-90"></div>
        <div class="sk-line sk-w-80"></div>
        <div class="sk-line sk-w-45"></div>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
withDefaults(defineProps<{
  variant?: 'kpi' | 'table' | 'cards' | 'detail'
  count?: number
  rows?: number
}>(), {
  variant: 'table',
  count: 4,
  rows: 5,
})
</script>

<style scoped>
.app-skeleton.variant-kpi {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
}

.app-skeleton.variant-cards {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
}

.sk-card,
.sk-table-box {
  padding: 18px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  box-shadow: var(--shadow-xs);
}

.sk-card {
  display: grid;
  gap: 12px;
}

.sk-card-tall {
  min-height: 170px;
  align-content: start;
}

.sk-row-between {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.sk-circle {
  width: 38px;
  height: 38px;
  border-radius: 10px;
  background: linear-gradient(90deg, #ecf2f1 25%, #f5f9f8 50%, #ecf2f1 75%);
  background-size: 200% 100%;
  animation: sk-shimmer 1.4s ease-in-out infinite;
}

.sk-line {
  height: 14px;
  border-radius: 6px;
  background: linear-gradient(90deg, #ecf2f1 25%, #f5f9f8 50%, #ecf2f1 75%);
  background-size: 200% 100%;
  animation: sk-shimmer 1.4s ease-in-out infinite;
}

.sk-xs { height: 10px; }
.sk-sm { height: 12px; }
.sk-lg { height: 26px; }
.sk-w-10 { width: 10%; }
.sk-w-15 { width: 15%; }
.sk-w-20 { width: 20%; }
.sk-w-25 { width: 25%; }
.sk-w-30 { width: 30%; }
.sk-w-35 { width: 35%; }
.sk-w-40 { width: 40%; }
.sk-w-45 { width: 45%; }
.sk-w-50 { width: 50%; }
.sk-w-60 { width: 60%; }
.sk-w-75 { width: 75%; }
.sk-w-80 { width: 80%; }
.sk-w-90 { width: 90%; }

.sk-table-head,
.sk-table-row {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 13px 6px;
}

.sk-table-head {
  border-bottom: 1px solid var(--color-border);
}

.sk-table-head .sk-line {
  flex: 1;
}

.sk-table-row + .sk-table-row {
  border-top: 1px solid #eef4f3;
}

@keyframes sk-shimmer {
  0% { background-position: 200% 0; }
  100% { background-position: -200% 0; }
}

@media (max-width: 1024px) {
  .app-skeleton.variant-kpi { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .app-skeleton.variant-cards { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}

@media (max-width: 640px) {
  .app-skeleton.variant-kpi,
  .app-skeleton.variant-cards { grid-template-columns: 1fr; }
}

@media (prefers-reduced-motion: reduce) {
  .sk-line,
  .sk-circle {
    animation: none;
  }
}
</style>
