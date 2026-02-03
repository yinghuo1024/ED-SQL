<template>
  <div class="main-layout h-screen flex content-bg">
    <!-- 左侧导航栏 - 极简、低视觉权重 -->
    <aside
      class="sidebar flex-shrink-0 flex flex-col transition-[width] duration-200 ease-out overflow-hidden"
      :class="sidebarCollapsed ? 'sidebar-collapsed' : 'w-[260px]'"
    >
      <!-- 顶部: 项目 Logo + 收起 -->
      <div
        class="sidebar-header flex items-center justify-between shrink-0"
        :class="{ 'sidebar-header-collapsed': sidebarCollapsed }"
      >
        <template v-if="!sidebarCollapsed">
          <button
            class="sidebar-logo flex items-center gap-2.5 min-w-0 flex-1 rounded-lg transition-colors shrink-0"
            title="回到首页"
            @click="goHome"
          >
            <div class="logo-icon w-9 h-9 rounded-lg flex items-center justify-center shrink-0 bg-[var(--brand)] text-white">
              <el-icon :size="20"><DataLine /></el-icon>
            </div>
            <span class="logo-text text-sm font-semibold text-[var(--text-title)] truncate">ED-SQL</span>
          </button>
          <button
            class="sidebar-toggle-btn flex items-center justify-center w-8 h-8 rounded-lg transition-colors shrink-0"
            title="收起边栏"
            @click="sidebarCollapsed = true"
          >
            <el-icon :size="16"><DArrowLeft /></el-icon>
          </button>
        </template>
        <button
          v-else
          class="sidebar-header-combined flex items-center justify-center w-9 h-9 rounded-lg transition-colors shrink-0 mx-auto"
          :title="headerHover ? '展开边栏' : '回到首页'"
          @mouseenter="headerHover = true"
          @mouseleave="headerHover = false"
          @click="sidebarCollapsed = false"
        >
          <el-icon :size="20" class="combined-icon-chat" :class="{ 'combined-icon-hidden': headerHover }">
            <DataLine />
          </el-icon>
          <el-icon :size="16" class="combined-icon-expand absolute" :class="{ 'combined-icon-visible': headerHover }">
            <DArrowRight />
          </el-icon>
        </button>
      </div>

      <!-- 主操作: 新任务 -->
      <div class="sidebar-primary shrink-0">
        <button
          class="new-task-btn w-full flex items-center justify-center gap-2 rounded-lg text-sm font-medium transition-all"
          title="新任务"
          @click="goHome"
        >
          <el-icon :size="18"><Plus /></el-icon>
          <span class="menu-item-label">新任务</span>
        </button>
      </div>

      <!-- 导航菜单: 数据中心、记忆管理、任务历史、搜索对话 -->
      <nav class="sidebar-menu flex-1 overflow-y-auto">
        <div class="menu-section">
          <template v-for="item in menuItems" :key="item.index">
            <button
              class="menu-item w-full flex items-center gap-3 rounded-lg text-left text-sm transition-all duration-200"
              :title="item.label"
              :class="[
                isMenuActive(item) ? 'menu-item-active' : 'menu-item-inactive'
              ]"
              @click="handleMenuSelect(item.index)"
            >
              <el-icon :size="17"><component :is="item.icon" /></el-icon>
              <span class="menu-item-label flex-1 truncate">{{ item.label }}</span>
            </button>
          </template>
        </div>
      </nav>

      <!-- 你的对话：持久上下文索引，弱视觉权重 -->
      <div class="sidebar-conversations shrink-0">
        <template v-if="!sidebarCollapsed">
          <label class="conversations-label">你的对话</label>
          <el-select
            v-model="currentConversationId"
            class="conversations-select"
            placeholder="选择对话"
            size="small"
            popper-class="conversations-popper"
          >
            <el-option
              v-for="item in conversationList"
              :key="item.id"
              :label="item.title"
              :value="item.id"
            />
            <template v-if="conversationList.length === 0" #empty>
              <span class="conversations-empty">暂无对话</span>
            </template>
          </el-select>
        </template>
      </div>

      <!-- 底部: 个人信息，点击弹出菜单（含系统设置） -->
      <div class="sidebar-footer shrink-0">
        <el-dropdown
          trigger="click"
          placement="top-start"
          popper-class="user-dropdown-popper"
          @command="handleUserCommand"
        >
          <div
            class="user-block flex items-center gap-3 rounded-xl transition-colors cursor-pointer"
            title="个人信息"
          >
            <div class="user-avatar w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0">
              <el-icon :size="16"><UserFilled /></el-icon>
            </div>
            <div v-show="!sidebarCollapsed" class="user-block-text flex-1 min-w-0 truncate">
              <p class="text-sm text-[var(--text-title)] truncate">泪水打湿洋芋粑</p>
              <p class="text-xs text-[var(--text-muted)] truncate">admin@test.com</p>
            </div>
          </div>
          <template #dropdown>
            <el-dropdown-menu class="user-dropdown-menu">
              <el-dropdown-item command="profile" class="user-dropdown-item">
                <el-icon><UserFilled /></el-icon>
                <span>个人信息</span>
              </el-dropdown-item>
              <el-dropdown-item command="settings" class="user-dropdown-item">
                <el-icon><Tools /></el-icon>
                <span>系统设置</span>
              </el-dropdown-item>
              <el-dropdown-item command="logout" class="user-dropdown-item">
                <el-icon><TurnOff /></el-icon>
                <span>退出</span>
              </el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </div>
    </aside>

    <!-- 右侧内容区（统一背景色） -->
    <main class="content-area flex-1 flex flex-col min-w-0 content-bg">
      <router-view />
    </main>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Connection,
  CollectionTag,
  DataLine,
  List,
  Search,
  Tools,
  Plus,
  UserFilled,
  DArrowLeft,
  DArrowRight,
  TurnOff,
} from '@element-plus/icons-vue'

const route = useRoute()
const router = useRouter()
const sidebarCollapsed = ref(false)
const headerHover = ref(false)

// 你的对话：占位列表，后续可接入对话历史 API
const currentConversationId = ref<string>('')
const conversationList = ref<Array<{ id: string; title: string }>>([])

const activeMenu = computed(() => {
  const path = route.path
  if (path === '/' || path === '/home') return 'home'
  if (path.startsWith('/chat')) return 'history'
  if (path.startsWith('/search')) return 'search'
  if (path.startsWith('/datasource')) return 'datacenter'
  if (path.startsWith('/knowledge')) return 'schema'
  return 'home'
})

const isMenuActive = (item: { index: string }) => activeMenu.value === item.index

const menuItems = [
  { index: 'datacenter', label: '数据中心', icon: Connection },
  { index: 'schema', label: '记忆管理', icon: CollectionTag },
  { index: 'history', label: '任务历史', icon: List },
  { index: 'search', label: '搜索对话', icon: Search },
]

const handleMenuSelect = (index: string) => {
  const routeMap: Record<string, string> = {
    home: '/home',
    history: '/chat',
    search: '/search',
    datacenter: '/datasource',
    schema: '/knowledge/terms',
  }
  if (routeMap[index]) router.push(routeMap[index])
}

const goHome = () => {
  router.push('/home')
}

const handleUserCommand = (command: string) => {
  if (command === 'settings') {
    router.push('/settings')
  }
}
</script>


<style lang="scss" scoped>
.content-bg {
  background: var(--content-bg);
}

.sidebar {
  color: var(--text-title);
  background: var(--sidebar-bg);
  border-right: 1px solid var(--border-light);
}

.sidebar-header {
  padding: 1rem 1.25rem;
  gap: 0.75rem;
}

.sidebar-primary {
  padding: 0 1rem 1.25rem;
}

.sidebar-primary .new-task-btn {
  padding: 0.75rem 1rem;
}

.sidebar-menu {
  padding: 0.5rem 1rem 1rem;
}

.menu-section {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.menu-item {
  padding: 0.75rem 0.875rem;
}

/* 你的对话：持久上下文索引，窄宽度、弱视觉权重、文本为主 */
.sidebar-conversations {
  padding: 0 1rem 0.75rem;
  border-top: 1px solid var(--border-light);
}

.conversations-label {
  display: block;
  font-size: 11px;
  color: var(--text-muted);
  margin-bottom: 0.375rem;
  font-weight: 400;
  letter-spacing: 0.01em;
}

.conversations-select {
  width: 100%;
  font-size: 12px;
}

.conversations-select :deep(.el-input__wrapper) {
  box-shadow: 0 0 0 1px var(--border-light);
  background: var(--sidebar-bg);
  border-radius: 6px;
  min-height: 28px;
}

.conversations-select :deep(.el-input__inner) {
  color: var(--text-body);
  font-size: 12px;
}

.conversations-select :deep(.el-input__wrapper:hover) {
  box-shadow: 0 0 0 1px var(--border-medium);
}

.conversations-empty {
  font-size: 12px;
  color: var(--text-muted);
}

.sidebar-footer {
  padding: 1rem 1.25rem;
}

.sidebar-footer .user-block {
  padding: 0.625rem 0.75rem;
}

.sidebar {
  &.sidebar-collapsed {
    width: 64px;
    min-width: 64px;

    .sidebar-header {
      flex-direction: column;
      align-items: center;
      gap: 6px;
      padding: 12px 0;
    }
    .sidebar-menu {
      padding-left: 8px;
      padding-right: 8px;
    }
    .menu-item-label,
    .expand-icon {
      display: none;
    }
    .menu-item,
    .new-chat-btn {
      justify-content: center;
      padding-left: 0.5rem;
      padding-right: 0.5rem;
    }
    .sidebar-conversations {
      display: none;
    }
    .sidebar-footer {
      padding-left: 8px;
      padding-right: 8px;
    }
    .user-block {
      justify-content: center;
      padding: 8px;
    }
  }

  &::-webkit-scrollbar {
    width: 5px;
  }
  &::-webkit-scrollbar-track {
    background: transparent;
  }
  &::-webkit-scrollbar-thumb {
    background: rgba(0, 0, 0, 0.15);
    border-radius: 10px;
  }
  &::-webkit-scrollbar-thumb:hover {
    background: rgba(0, 0, 0, 0.25);
  }
}

.sidebar-logo {
  color: inherit;
  background: transparent;
  border: none;
  cursor: pointer;
}
.sidebar-logo:hover {
  background: var(--hover-bg);
}
.sidebar-logo:hover .logo-icon {
  background: var(--brand-hover);
}

.new-task-btn {
  background: var(--brand);
  color: #fff;
  border: none;
}
.new-task-btn:hover {
  background: var(--brand-hover);
  color: #fff;
}

.sidebar-toggle-btn {
  color: var(--text-secondary);
  background: transparent;
  &:hover {
    background: var(--hover-bg);
    color: var(--text-title);
  }
}

.sidebar-header-combined {
  position: relative;
  color: var(--text-title);
  background: transparent;
  &:hover {
    background: var(--hover-bg);
    color: var(--brand);
  }
  .combined-icon-chat {
    transition: opacity 0.15s ease;
  }
  .combined-icon-chat.combined-icon-hidden {
    opacity: 0;
    pointer-events: none;
  }
  .combined-icon-expand {
    position: absolute;
    left: 50%;
    top: 50%;
    transform: translate(-50%, -50%);
    opacity: 0;
    transition: opacity 0.15s ease;
  }
  .combined-icon-expand.combined-icon-visible {
    opacity: 1;
  }
}

.new-chat-btn {
  color: var(--text-secondary);
  background: transparent;
  &:hover {
    background: rgba(22, 119, 255, 0.08);
    color: var(--brand);
  }
}

.menu-item-inactive {
  color: var(--text-secondary);
  &:hover {
    background: var(--hover-bg);
    color: var(--text-title);
  }
}

.menu-item-active {
  background: rgba(22, 119, 255, 0.08);
  color: var(--brand);
  font-weight: 500;
  border-left: 3px solid var(--brand);
  padding-left: calc(0.75rem - 3px);
}

.sidebar-footer {
  border-top: 1px solid var(--border-light);
}

.user-block:hover {
  background: var(--hover-bg);
}

.user-avatar {
  background: linear-gradient(135deg, #d0d1d4 0%, #b8b9bd 100%);
  color: var(--text-secondary);
}
</style>
