<template>
  <nav class="knowledge-nav">
    <router-link
      v-for="item in tabs"
      :key="item.path"
      :to="item.path"
      class="nav-item"
      :class="{ active: isActive(item.path) }"
    >
      {{ item.label }}
    </router-link>
  </nav>
</template>

<script setup lang="ts">
import { useRoute } from 'vue-router'

const tabs = [
  { path: '/knowledge/terms', label: '常用查询解析' },
  { path: '/knowledge/synonyms', label: '同义词解释' },
  { path: '/knowledge/business', label: '业务逻辑解释' },
  { path: '/knowledge/memory', label: '记忆管理' },
]

const route = useRoute()
function isActive(path: string) {
  return route.path === path
}
</script>

<style lang="scss" scoped>
.knowledge-nav {
  display: flex;
  gap: 4px;
  margin-bottom: 20px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--border-light);
}

.nav-item {
  padding: 8px 16px;
  border-radius: var(--radius-md);
  font-size: 14px;
  color: var(--text-secondary);
  text-decoration: none;
  transition: all 0.2s;
}

.nav-item:hover {
  color: var(--brand);
  background: var(--bg-hover);
}

.nav-item.active {
  color: var(--brand);
  font-weight: 500;
  background: var(--brand-light);
}
</style>
