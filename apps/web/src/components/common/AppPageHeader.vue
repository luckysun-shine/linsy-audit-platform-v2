<template>
  <header class="app-page-header">
    <div class="header-main">
      <div v-if="eyebrow || statusText" class="header-meta">
        <span v-if="eyebrow" class="ui-eyebrow">{{ eyebrow }}</span>
        <span v-if="statusText" class="ui-status" :class="`ui-status--${statusTone}`">{{ statusText }}</span>
      </div>
      <h1>{{ title }}</h1>
      <p v-if="description">{{ description }}</p>
    </div>
    <div v-if="$slots.actions" class="header-actions">
      <slot name="actions" />
    </div>
  </header>
</template>

<script setup lang="ts">
withDefaults(defineProps<{
  title: string
  eyebrow?: string
  description?: string
  statusText?: string
  statusTone?: 'neutral' | 'success' | 'warning' | 'danger' | 'info'
}>(), {
  eyebrow: '',
  description: '',
  statusText: '',
  statusTone: 'neutral',
})
</script>

<style scoped>
.app-page-header {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: var(--space-5);
  margin-bottom: var(--space-5);
}

.header-main {
  min-width: 0;
}

.header-meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
  margin-bottom: 6px;
}

.header-main h1 {
  margin: 0;
  color: var(--color-text);
  font-size: clamp(22px, 1.75vw, 26px);
  font-weight: var(--weight-bold);
  line-height: 1.25;
  letter-spacing: -0.02em;
}

.header-main p {
  margin: 6px 0 0;
  max-width: 780px;
  color: var(--color-text-secondary);
  font-size: 13px;
  line-height: 1.6;
}

.header-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
  flex-shrink: 0;
}

@media (max-width: 820px) {
  .app-page-header {
    flex-direction: column;
    align-items: flex-start;
  }

  .header-actions {
    width: 100%;
  }
}
</style>
