<template>
  <div class="search-container p-8 min-h-full">
    <div class="max-w-2xl mx-auto">
      <div class="mb-8">
        <h1 class="text-2xl font-semibold text-[var(--text-title)] mb-2">搜索对话</h1>
        <p class="text-sm text-[var(--text-body)]">按关键词搜索历史对话内容</p>
      </div>

      <div class="search-box mb-8">
        <el-input
          v-model="keyword"
          placeholder="输入关键词搜索对话…"
          size="large"
          clearable
          class="search-input"
          @keyup.enter="doSearch"
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
          <template #append>
            <el-button :icon="Search" @click="doSearch">搜索</el-button>
          </template>
        </el-input>
      </div>

      <div v-if="!searched" class="empty-hint text-center py-12 text-[var(--text-muted)] text-sm">
        输入关键词后按回车或点击搜索
      </div>
      <div v-else-if="!keyword.trim()" class="empty-hint text-center py-12 text-[var(--text-muted)] text-sm">
        请输入搜索关键词
      </div>
      <div v-else class="search-result">
        <p class="text-sm text-[var(--text-muted)] mb-4">
          暂无对话记录或搜索接口未接入，请先在「任务历史」中发起对话。
        </p>
        <el-button type="primary" text @click="goToChat">前往任务历史</el-button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { Search } from '@element-plus/icons-vue'

const router = useRouter()
const keyword = ref('')
const searched = ref(false)

function doSearch() {
  searched.value = true
  // 后续可接入对话搜索 API
}

function goToChat() {
  router.push('/chat')
}
</script>

<style lang="scss" scoped>
.search-container {
  background: var(--content-bg);
}

.search-input :deep(.el-input-group__append) {
  padding: 0;
  border: none;
  background: transparent;
}
.search-input :deep(.el-input__wrapper) {
  border-radius: 8px;
  box-shadow: 0 0 0 1px var(--border-light);
}
</style>
