<template>
  <div class="search-container p-8 min-h-full">
    <div class="max-w-2xl mx-auto">
      <div class="mb-8">
        <h1 class="text-2xl font-bold mb-2 page-title">搜索对话</h1>
        <p class="text-sm page-subtitle">按关键词搜索历史对话内容</p>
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
            <el-icon class="search-icon"><Search /></el-icon>
          </template>
          <template #append>
            <el-button :icon="Search" @click="doSearch" class="search-btn">搜索</el-button>
          </template>
        </el-input>
      </div>

      <div v-if="!searched" class="empty-hint text-center py-16">
        <div class="hint-icon mb-6">
          <el-icon :size="56"><Search /></el-icon>
        </div>
        <p class="text-sm">输入关键词后按回车或点击搜索</p>
      </div>
      <div v-else-if="!keyword.trim()" class="empty-hint text-center py-16">
        <p class="text-sm">请输入搜索关键词</p>
      </div>
      <div v-else class="search-result soft-card p-8 text-center">
        <p class="text-sm mb-6 result-text">
          暂无对话记录或搜索接口未接入，请先发起对话。
        </p>
        <el-button type="primary" size="large" @click="goToChat">前往对话</el-button>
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
}

function goToChat() {
  router.push('/chat')
}
</script>

<style lang="scss" scoped>
/* ========================================
   搜索页面 - ChatGPT 风格白色主题
   ======================================== */
.search-container {
  background: var(--bg-primary);
}

.page-title {
  color: var(--text-title);
}

.page-subtitle {
  color: var(--text-secondary);
}

/* ========================================
   搜索框
   ======================================== */
.search-box {
  .search-input {
    :deep(.el-input__wrapper) {
      background: var(--bg-card) !important;
      border-radius: var(--radius-xl) !important;
      box-shadow: var(--shadow-md) !important;
      border: 1px solid var(--border-light);
      padding-left: 16px;
      
      &:hover {
        border-color: var(--border-medium);
      }
      
      &.is-focus {
        border-color: var(--brand);
        box-shadow: var(--shadow-lg), 0 0 0 3px var(--brand-light) !important;
      }
    }
    
    :deep(.el-input-group__append) {
      padding: 0;
      border: none;
      background: transparent;
      box-shadow: none;
    }
  }
  
  .search-icon {
    color: var(--text-muted);
  }
  
  .search-btn {
    background: linear-gradient(135deg, var(--brand) 0%, var(--accent-purple) 100%) !important;
    border: none !important;
    color: #fff !important;
    border-radius: 0 var(--radius-xl) var(--radius-xl) 0 !important;
    padding: 0 24px !important;
    font-weight: 500;
    
    &:hover {
      opacity: 0.9;
    }
  }
}

/* ========================================
   空状态
   ======================================== */
.empty-hint {
  color: var(--text-muted);
  
  .hint-icon {
    color: var(--border-medium);
  }
}

/* ========================================
   搜索结果
   ======================================== */
.search-result {
  border-radius: var(--radius-2xl);
}

.result-text {
  color: var(--text-muted);
}
</style>
