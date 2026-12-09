<template>
  <div class="app-empty ui-empty">
    <div class="empty-icon">
      <el-icon :size="26"><component :is="icon" /></el-icon>
    </div>
    <strong>{{ title }}</strong>
    <p v-if="description">{{ description }}</p>
    <div v-if="$slots.action" class="empty-actions">
      <slot name="action" />
    </div>
  </div>
</template>

<script setup lang="ts">
import type { Component } from 'vue'
import { FolderOpened } from '@element-plus/icons-vue'

withDefaults(defineProps<{
  title?: string
  description?: string
  icon?: Component
}>(), {
  title: '暂无相关数据',
  description: '可尝试调整筛选条件，或新建一条记录。',
  icon: () => FolderOpened,
})
</script>

<style scoped>
.app-empty {
  min-height: 220px;
  padding: 40px 24px;
}

.empty-icon {
  width: 52px;
  height: 52px;
  display: grid;
  place-items: center;
  border: 1px solid var(--color-border);
  border-radius: 14px;
  color: var(--linsy-immersive);
  background: var(--color-surface-soft);
}

.app-empty strong {
  color: var(--color-text);
  font-size: 15px;
  font-weight: var(--weight-semibold);
}

.app-empty p {
  margin: 0;
  max-width: 380px;
  color: var(--color-text-secondary);
  font-size: 13px;
  line-height: 1.6;
}

.empty-actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 8px;
  margin-top: 6px;
}
</style>
