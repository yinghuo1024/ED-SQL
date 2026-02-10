<template>
  <div class="main-layout h-screen flex">
    <!-- 左侧导航栏 - ChatGPT 风格 -->
    <aside
      class="sidebar flex-shrink-0 flex flex-col transition-[width] duration-300 ease-out overflow-hidden"
      :class="sidebarCollapsed ? 'sidebar-collapsed' : 'w-[260px]'"
    >
      <!-- 顶部: 项目 Logo + 收起 -->
      <div
        class="sidebar-header flex items-center justify-between shrink-0"
        :class="{ 'sidebar-header-collapsed': sidebarCollapsed }"
      >
        <template v-if="!sidebarCollapsed">
          <button
            class="sidebar-logo flex items-center gap-2.5 min-w-0 flex-1 rounded-2xl transition-all shrink-0 px-3 py-2"
            title="回到首页"
            @click="goHome"
          >
            <div class="logo-icon w-9 h-9 rounded-xl flex items-center justify-center shrink-0">
              <el-icon :size="20"><DataLine /></el-icon>
            </div>
            <span class="logo-text text-[15px] font-semibold truncate">ED-SQL</span>
          </button>
          <button
            class="sidebar-toggle-btn flex items-center justify-center w-8 h-8 rounded-xl transition-all shrink-0"
            title="收起边栏"
            @click="sidebarCollapsed = true"
          >
            <el-icon :size="16"><DArrowLeft /></el-icon>
          </button>
        </template>
        <button
          v-else
          class="sidebar-header-combined flex items-center justify-center w-10 h-10 rounded-xl transition-all shrink-0 mx-auto"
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
          class="new-task-btn w-full flex items-center justify-center gap-2 rounded-2xl text-sm font-medium transition-all"
          title="新任务"
          @click="goHome"
        >
          <el-icon :size="18"><Plus /></el-icon>
          <span class="menu-item-label">新任务</span>
        </button>
      </div>

      <!-- 导航菜单 -->
      <nav class="sidebar-menu flex-1 overflow-y-auto">
        <div class="menu-section">
          <template v-for="item in menuItems" :key="item.index">
            <button
              class="menu-item w-full flex items-center gap-3 rounded-xl text-left text-sm transition-all duration-200"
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

        <!-- 你的对话 -->
        <div v-if="!sidebarCollapsed" class="sidebar-conversations">
          <label class="conversations-label">你的对话</label>
          <el-select
            v-model="currentConversationId"
            class="conversations-select conversations-select--borderless"
            placeholder="暂无对话"
            size="small"
            popper-class="conversations-popper"
          >
            <el-option
              v-for="item in conversationList"
              :key="item.id"
              :label="item.title"
              :value="item.id"
            />
          </el-select>
        </div>
      </nav>

      <!-- 底部: 个人信息 -->
      <div class="sidebar-footer shrink-0">
        <el-dropdown
          trigger="click"
          placement="top-start"
          popper-class="user-dropdown-popper"
          @command="handleUserCommand"
        >
          <div
            class="user-block flex items-center gap-3 rounded-2xl transition-all cursor-pointer"
            title="个人信息"
          >
            <div class="user-avatar w-9 h-9 rounded-xl flex items-center justify-center flex-shrink-0">
              <el-icon :size="16"><UserFilled /></el-icon>
            </div>
            <div v-show="!sidebarCollapsed" class="user-block-text flex-1 min-w-0 truncate">
              <p class="text-sm font-medium truncate user-name">{{ authStore.user?.username ?? '未登录' }}</p>
              <p class="text-xs truncate user-email">{{ authStore.user?.email || '—' }}</p>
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

    <!-- 右侧内容区 -->
    <main class="content-area flex-1 flex flex-col min-w-0">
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
  Search,
  Tools,
  Plus,
  UserFilled,
  DArrowLeft,
  DArrowRight,
  TurnOff,
} from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const sidebarCollapsed = ref(false)
const headerHover = ref(false)

const currentConversationId = ref<string>('')
const conversationList = ref<Array<{ id: string; title: string }>>([])

const activeMenu = computed(() => {
  const path = route.path
  if (path === '/' || path === '/home') return 'home'
  if (path.startsWith('/chat')) return ''
  if (path.startsWith('/search')) return 'search'
  if (path.startsWith('/datasource')) return 'datacenter'
  if (path.startsWith('/knowledge')) return 'schema'
  if (path.startsWith('/profile')) return ''
  return 'home'
})

const isMenuActive = (item: { index: string }) => activeMenu.value === item.index

const menuItems = [
  { index: 'datacenter', label: '数据中心', icon: Connection },
  { index: 'schema', label: '记忆管理', icon: CollectionTag },
  { index: 'search', label: '搜索对话', icon: Search },
]

const handleMenuSelect = (index: string) => {
  const routeMap: Record<string, string> = {
    home: '/home',
    search: '/search',
    datacenter: '/datasource',
    schema: '/knowledge/memory',
  }
  if (routeMap[index]) router.push(routeMap[index])
}

const goHome = () => {
  router.push('/home')
}

const handleUserCommand = (command: string) => {
  if (command === 'profile') {
    router.push('/profile')
  } else if (command === 'settings') {
    router.push('/settings')
  } else if (command === 'logout') {
    authStore.logout()
    router.replace('/login')
  }
}
</script>


<style lang="scss" scoped>
/* ========================================
   主布局 - ChatGPT 风格白色主题
   ======================================== */
.main-layout {
  background: var(--bg-secondary);
}

.content-area {
  background: var(--bg-primary);
  border-radius: var(--radius-2xl) 0 0 var(--radius-2xl);
  box-shadow: var(--shadow-lg);
  margin: 8px 0 8px 0;
  overflow: hidden;
}

/* ========================================
   侧边栏
   ======================================== */
.sidebar {
  background: var(--bg-sidebar);
  padding: 8px;
}

.sidebar-header {
  padding: 8px;
  gap: 0.5rem;
}

.sidebar-primary {
  padding: 0 8px 16px;
}

.sidebar-primary .new-task-btn {
  padding: 12px 16px;
}

.sidebar-menu {
  padding: 0 8px 16px;
}

.menu-section {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.menu-item {
  padding: 10px 12px;
}

/* ========================================
   Logo 样式
   ======================================== */
.sidebar-logo {
  color: var(--text-title);
  background: transparent;
  border: none;
  cursor: pointer;
}

.sidebar-logo:hover {
  background: var(--bg-hover);
}

.logo-icon {
  background: linear-gradient(135deg, var(--brand) 0%, var(--accent-purple) 100%);
  color: #fff;
  box-shadow: var(--shadow-md);
}

.logo-text {
  color: var(--text-title);
}

/* ========================================
   新任务按钮
   ======================================== */
.new-task-btn {
  background: linear-gradient(135deg, var(--brand) 0%, var(--accent-purple) 100%);
  color: #fff;
  border: none;
  box-shadow: var(--shadow-md);
  
  &:hover {
    box-shadow: var(--shadow-lg);
    transform: translateY(-1px);
  }
}

/* ========================================
   菜单项
   ======================================== */
.menu-item-inactive {
  color: var(--text-secondary);
  
  &:hover {
    background: var(--bg-hover);
    color: var(--brand);
  }
}

.menu-item-active {
  background: var(--brand-light);
  color: var(--brand);
  font-weight: 500;
}

/* ========================================
   对话列表
   ======================================== */
.sidebar-conversations {
  margin-top: 20px;
  padding: 0;
}

.conversations-label {
  display: block;
  font-size: 12px;
  color: var(--text-muted);
  margin-bottom: 8px;
  font-weight: 500;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.conversations-select {
  width: 100%;
  font-size: 13px;
}

.conversations-select--borderless :deep(.el-select__wrapper) {
  box-shadow: none !important;
  background: transparent !important;
  border: none !important;
  border-radius: 0;
  min-height: 32px;
  padding-left: 0;
}

.conversations-select--borderless :deep(.el-select__wrapper:hover) {
  background: var(--bg-hover) !important;
  border-radius: var(--radius-md);
}

.conversations-select--borderless :deep(.el-select__placeholder) {
  color: var(--text-muted);
  font-size: 13px;
}

.conversations-select--borderless :deep(.el-select__selected-item) {
  color: var(--text-body);
  font-size: 13px;
}

.conversations-select--borderless :deep(.el-select__suffix) {
  display: none;
}

/* ========================================
   侧边栏底部
   ======================================== */
.sidebar-footer {
  padding: 8px;
  border-top: 1px solid var(--border-light);
  margin-top: 8px;
}

.sidebar-footer .user-block {
  padding: 10px 12px;
}

.user-block:hover {
  background: var(--bg-hover);
}

.user-name {
  color: var(--text-title);
}

.user-email {
  color: var(--text-muted);
}

.user-avatar {
  background: linear-gradient(135deg, var(--brand) 0%, var(--accent-purple) 100%);
  color: #fff;
}

/* ========================================
   收起状态
   ======================================== */
.sidebar.sidebar-collapsed {
  width: 72px;
  min-width: 72px;

  .sidebar-header {
    flex-direction: column;
    align-items: center;
    gap: 8px;
    padding: 8px;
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
    padding: 12px;
  }
  
  .sidebar-conversations {
    display: none;
  }
  
  .sidebar-footer {
    padding: 8px;
  }
  
  .user-block {
    justify-content: center;
    padding: 10px;
  }
}

/* ========================================
   切换按钮
   ======================================== */
.sidebar-toggle-btn {
  color: var(--text-secondary);
  background: transparent;
  
  &:hover {
    background: var(--bg-hover);
    color: var(--brand);
  }
}

.sidebar-header-combined {
  position: relative;
  color: var(--text-title);
  background: var(--bg-hover);
  
  &:hover {
    background: var(--brand-light);
    color: var(--brand);
  }
  
  .combined-icon-chat {
    transition: opacity 0.2s ease;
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
    transition: opacity 0.2s ease;
  }
  
  .combined-icon-expand.combined-icon-visible {
    opacity: 1;
  }
}

/* ========================================
   滚动条
   ======================================== */
.sidebar {
  &::-webkit-scrollbar {
    width: 4px;
  }
  
  &::-webkit-scrollbar-track {
    background: transparent;
  }
  
  &::-webkit-scrollbar-thumb {
    background: var(--border-medium);
    border-radius: var(--radius-full);
  }
  
  &::-webkit-scrollbar-thumb:hover {
    background: var(--text-muted);
  }
}
</style>
