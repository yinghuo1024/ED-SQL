<template>
  <el-icon v-if="iconExists">
    <component :is="iconName" />
  </el-icon>
  <span v-else class="icon-placeholder">{{ fallback }}</span>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

const props = defineProps<{
  name: string
  fallback?: string
}>()

const availableIcons = Object.keys(ElementPlusIconsVue)
const iconExists = computed(() => availableIcons.includes(props.name))
const iconName = computed(() => props.name)
</script>

<style scoped>
.icon-placeholder {
  display: inline-block;
  width: 1em;
  height: 1em;
  text-align: center;
  line-height: 1;
}
</style>

