<template>
  <nav class="partner-module-nav" aria-label="合作商画像子模块">
    <router-link
      v-for="item in items"
      :key="item.to"
      :to="item.to"
      :class="{ active: isActive(item) }"
    >{{ item.label }}</router-link>
  </nav>
</template>

<script setup lang="ts">
import { useRoute } from 'vue-router'

const route = useRoute()
const items = [
  { to: '/supervision/partners', label: '合作商查询库', match: (path: string) => path === '/supervision/partners' || /^\/supervision\/partners\/BP-/.test(path) },
  { to: '/supervision/partners/relation-graph', label: '关系图谱', match: (path: string) => path.startsWith('/supervision/partners/relation-graph') },
  { to: '/supervision/partners/person-search', label: '自然人反查', match: (path: string) => path.startsWith('/supervision/partners/person-search') },
  { to: '/supervision/partners/clusters', label: '关联团伙', match: (path: string) => path.startsWith('/supervision/partners/clusters') },
  { to: '/supervision/partners/watchlist', label: '关注 / 黑白名单', match: (path: string) => /\/supervision\/partners\/(watchlist|blacklist|whitelist)$/.test(path) },
  { to: '/system/partner-risk', label: '规则配置', match: (path: string) => path.startsWith('/system/partner-risk') },
]

function isActive(item: (typeof items)[number]) {
  return item.match(route.path)
}
</script>
