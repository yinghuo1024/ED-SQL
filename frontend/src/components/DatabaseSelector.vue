<template>
  <div class="database-selector">
    <el-select
      v-model="selectedDatabase"
      placeholder="请选择数据库"
      size="large"
      class="w-full"
      @change="handleDatabaseChange"
    >
      <el-option
        v-for="db in availableDatabases"
        :key="db.name"
        :label="db.label"
        :value="db.name"
      >
        <div class="flex items-center gap-2">
          <el-icon><Connection /></el-icon>
          <span>{{ db.label }}</span>
          <span class="text-xs text-gray-400 ml-auto">({{ db.name }})</span>
        </div>
      </el-option>
    </el-select>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, watch } from 'vue'
import { useChatStore } from '@/stores/chat'
// 图标已在 main.ts 中全局注册

const chatStore = useChatStore()
const selectedDatabase = ref('')

const availableDatabases = chatStore.availableDatabases

onMounted(() => {
  selectedDatabase.value = chatStore.currentDatabase
})

// 监听 store 中的数据库变化
watch(() => chatStore.currentDatabase, (newValue) => {
  selectedDatabase.value = newValue
})

const handleDatabaseChange = (value: string) => {
  chatStore.setDatabase(value)
}
</script>

<style scoped>
.database-selector {
  min-width: 300px;
}
</style>

