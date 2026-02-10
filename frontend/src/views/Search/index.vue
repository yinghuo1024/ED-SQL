<template>
  <div class="search-container p-8 min-h-full">
    <div class="max-w-2xl mx-auto">
      <div class="mb-8">
        <h1 class="text-2xl font-bold mb-2 page-title">搜索对话</h1>
        <p class="text-sm page-subtitle">按关键词搜索历史对话内容（搜索消息内容）</p>
      </div>

      <div class="search-box mb-8">
        <el-input
          v-model="keyword"
          placeholder="输入关键词搜索对话…"
          size="large"
          clearable
          class="search-input"
          :disabled="loading"
          @keyup.enter="doSearch"
        >
          <template #prefix>
            <el-icon class="search-icon"><Search /></el-icon>
          </template>
          <template #append>
            <el-button :icon="Search" @click="doSearch" class="search-btn" :loading="loading">
              搜索
            </el-button>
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
      <div v-else-if="loading" class="empty-hint text-center py-16">
        <el-icon class="is-loading" :size="32"><Loading /></el-icon>
        <p class="text-sm mt-4">搜索中…</p>
      </div>
      <div v-else-if="error" class="search-result soft-card p-8 text-center">
        <p class="text-sm mb-6 result-text error-text">{{ error }}</p>
        <el-button type="primary" size="large" @click="doSearch">重试</el-button>
      </div>
      <div v-else-if="results.length === 0" class="search-result soft-card p-8 text-center">
        <p class="text-sm mb-6 result-text">未找到包含「{{ keyword }}」的对话内容。</p>
        <el-button type="primary" size="large" @click="goToChat">前往对话</el-button>
      </div>
      <div v-else class="search-result-list">
        <p class="result-summary text-sm mb-4">
          共 {{ total }} 条匹配消息
        </p>
        <div
          v-for="hit in results"
          :key="hit.message.id"
          class="result-item soft-card p-4 mb-3 cursor-pointer"
          @click="openChat(hit.session_id)"
        >
          <div class="result-item-header flex items-center gap-2 mb-2">
            <span class="session-title font-medium truncate">{{ hit.session_title || '未命名对话' }}</span>
            <el-tag size="small" :type="hit.message.role === 'user' ? 'primary' : 'info'">
              {{ hit.message.role === 'user' ? '用户' : '助手' }}
            </el-tag>
          </div>
          <p class="result-item-content text-sm">{{ hit.message.content }}</p>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { Search, Loading } from '@element-plus/icons-vue'
import { searchChatMessages, type ChatMessageSearchHit } from '@/api/chat'

const router = useRouter()
const keyword = ref('')
const searched = ref(false)
const loading = ref(false)
const error = ref('')
const results = ref<ChatMessageSearchHit[]>([])
const total = ref(0)

async function doSearch() {
  if (!keyword.value.trim()) {
    searched.value = true
    return
  }
  searched.value = true
  loading.value = true
  error.value = ''
  results.value = []
  total.value = 0
  try {
    const res = await searchChatMessages(keyword.value.trim(), 50, 0)
    results.value = res.items
    total.value = res.total
  } catch (e) {
    error.value = e instanceof Error ? e.message : '搜索失败，请重试'
  } finally {
    loading.value = false
  }
}

function openChat(sessionId: string) {
  router.push({ path: '/chat', query: { session_id: sessionId } })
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

  &.error-text {
    color: var(--el-color-danger);
  }
}

.result-summary {
  color: var(--text-secondary);
}

.search-result-list {
  .result-item {
    border-radius: var(--radius-xl);
    transition: background-color 0.2s;

    &:hover {
      background: var(--bg-hover, rgba(0, 0, 0, 0.04));
    }
  }

  .session-title {
    max-width: 240px;
  }

  .result-item-content {
    color: var(--text-secondary);
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }
}
</style>
