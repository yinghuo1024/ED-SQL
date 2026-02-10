<template>
  <div class="home-page min-h-full flex flex-col">
    <!-- Hero -->
    <section class="hero-section pt-20 pb-12 text-center">
      <h1 class="hero-title font-bold tracking-tight">
        Hi, I'm <span class="gradient-text">ED-SQL</span>
      </h1>
      <p class="hero-subtitle max-w-xl mx-auto mt-4 leading-relaxed">
        Ask data questions in natural language. The agent will understand your schema, generate SQL, execute queries, and produce insights automatically.
      </p>
    </section>

    <!-- 核心输入区：任务定义面板 -->
    <section class="task-panel-section flex-1 flex flex-col items-center px-4 pb-8">
      <div class="task-panel soft-card w-full max-w-2xl overflow-hidden">
        <div class="task-panel-body p-6">
          <el-input
            v-model="taskInput"
            type="textarea"
            :autosize="{ minRows: 4, maxRows: 12 }"
            placeholder="Describe your data question or analysis task…"
            class="task-input"
            @keydown="handleInputKeydown"
          />
        </div>
        <div class="task-panel-footer flex flex-wrap items-center justify-between gap-3 px-6 py-4">
          <el-dropdown
            trigger="click"
            class="database-picker"
            @command="handleDbSelect"
            @visible-change="(open: boolean) => open && authStore.isLoggedIn && loadDatasources()"
          >
            <span class="database-picker-trigger">
              <el-icon v-if="!selectedDatabase" class="database-picker-icon"><Plus /></el-icon>
              <template v-else>
                <span class="database-picker-label">{{ selectedLabel }}</span>
                <el-icon class="database-picker-arrow"><ArrowDown /></el-icon>
              </template>
            </span>
            <template #dropdown>
              <el-dropdown-menu class="database-picker-menu">
                <el-dropdown-item
                  v-for="db in availableDatabases"
                  :key="db.name"
                  :command="db"
                  :class="{ 'is-active': selectedDatabase === db.name }"
                >
                  <span class="database-picker-option-text">{{ db.label }}</span>
                </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
          <el-button
            type="primary"
            class="run-btn"
            :icon="Promotion"
            :loading="running"
            @click="runAnalysis"
          >
            运行
          </el-button>
        </div>
        <p v-if="!authStore.isLoggedIn" class="login-tip text-sm text-center py-2 text-[var(--text-muted)]">
          登录后选择数据源并开始提问
        </p>
      </div>
    </section>

    <!-- 示例任务 -->
    <section class="examples-section w-full max-w-2xl mx-auto px-4 pt-8 pb-20">
      <p class="examples-label text-sm mb-4 font-medium">示例任务</p>
      <div class="examples-grid grid gap-3 grid-cols-1 sm:grid-cols-2">
        <button
          v-for="ex in exampleTasks"
          :key="ex.text"
          type="button"
          class="example-card soft-card p-4 text-left"
          @click="selectExample(ex)"
        >
          <span class="example-card-text text-sm leading-snug">{{ ex.text }}</span>
        </button>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useChatStore } from '@/stores/chat'
import { useAuthStore } from '@/stores/auth'
import { getDataSources } from '@/api/datasource'
import { Promotion, Plus, ArrowDown } from '@element-plus/icons-vue'

const router = useRouter()
const chatStore = useChatStore()
const authStore = useAuthStore()

const taskInput = ref('')
const selectedDatabase = ref('')
const running = ref(false)

const availableDatabases = computed(() => chatStore.availableDatabases)

const selectedLabel = computed(() => {
  const db = availableDatabases.value.find((d) => d.name === selectedDatabase.value)
  return db?.label ?? selectedDatabase.value
})

function handleDbSelect(db: { name: string }) {
  selectedDatabase.value = db.name
}

async function loadDatasources() {
  try {
    const list = await getDataSources()
    if (list.length > 0) {
      chatStore.setAvailableDatabases(
        list.map((ds) => ({
          name: ds.name,
          label: ds.database_name || ds.name,
          id: ds.id,
        }))
      )
    }
  } catch {
    // 保留默认列表
  }
}

const exampleTasks = [
  { text: '统计各产品类型的数量', datasourceId: 3 },
  { text: '显示所有已终止的投资组合', datasourceId: 3 },
  { text: '显示所有成立时间早于2010年的对手方', datasourceId: 3 },
  { text: '计各组合类型的平均当前价值', datasourceId: 3 },
]

function selectExample(ex: { text: string; datasourceId?: number }) {
  taskInput.value = ex.text
  if (ex.datasourceId) {
    const db = availableDatabases.value.find((d) => d.id === ex.datasourceId)
    if (db) {
      selectedDatabase.value = db.name
    }
  }
}

function handleInputKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    runAnalysis()
  }
}

function runAnalysis() {
  const question = taskInput.value?.trim()
  if (!question) return
  if (!authStore.isLoggedIn) {
    const redirect = `/chat?q=${encodeURIComponent(question)}`
    router.push({ path: '/login', query: { redirect } })
    return
  }
  if (availableDatabases.value.length > 0 && !selectedDatabase.value) {
    selectedDatabase.value = availableDatabases.value[0].name
  }
  const db = availableDatabases.value.find((d) => d.name === selectedDatabase.value)
  if (db) {
    chatStore.setDatabase(db.name, db.id)
  }
  chatStore.setChatMode('nl2sql')
  running.value = true
  router.push({ path: '/chat', query: { q: question } })
  running.value = false
}

watch(
  () => chatStore.currentDatabase,
  (name) => {
    if (name) selectedDatabase.value = name
  },
  { immediate: true }
)

onMounted(() => {
  if (authStore.isLoggedIn) loadDatasources()
})
</script>

<style lang="scss" scoped>
/* ========================================
   主页 - ChatGPT 风格白色主题
   ======================================== */
.home-page {
  background: var(--bg-primary);
}

/* ========================================
   Hero 区域
   ======================================== */
.hero-section {
  animation: heroFade 0.5s ease-out;
}

.hero-title {
  font-size: clamp(2rem, 5vw, 3rem);
  color: var(--text-title);
  
  .gradient-text {
    background: linear-gradient(135deg, var(--brand) 0%, var(--accent-purple) 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
  }
}

.hero-subtitle {
  font-size: 1rem;
  color: var(--text-secondary);
}

/* ========================================
   任务输入面板
   ======================================== */
.task-panel-section {
  animation: panelFade 0.5s ease-out 0.1s both;
  margin-top: 1rem;
}

.task-panel {
  border-radius: var(--radius-2xl);
}

.task-panel-footer {
  background: var(--bg-card);
  border-radius: 0 0 var(--radius-2xl) var(--radius-2xl);
}

.task-panel :deep(.task-input) {
  --el-input-focus-border-color: transparent;
  --el-input-hover-border-color: transparent;
  --el-input-border-color: transparent;
  --el-input-bg-color: transparent;
}

.task-panel :deep(.task-input .el-textarea__inner) {
  box-shadow: none;
  border: none;
  padding: 0;
  font-size: 15px;
  line-height: 1.6;
  resize: none;
  background: transparent;
  color: var(--text-title);
}

.task-panel :deep(.task-input .el-textarea__inner::placeholder) {
  color: var(--text-muted);
}

/* ========================================
   数据源选择器：无框线，数据库名 + 下拉箭头在右侧
   ======================================== */
.database-picker {
  flex-shrink: 0;
}

.database-picker-trigger {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  cursor: pointer;
  color: var(--text-body);
  font-size: 14px;
  padding: 4px 0;
  background: transparent;
  border: none;
  min-width: 44px;

  &:hover {
    color: var(--brand);
  }
}

.database-picker-icon {
  font-size: 20px;
  color: var(--text-muted);

  .database-picker-trigger:hover & {
    color: var(--brand);
  }
}

.database-picker-label {
  white-space: nowrap;
}

.database-picker-arrow {
  font-size: 14px;
  color: var(--text-muted);
  margin-left: 2px;

  .database-picker-trigger:hover & {
    color: var(--brand);
  }
}

.database-picker-menu {
  min-width: 280px;
}

.database-picker-option-text {
  white-space: normal;
  word-break: break-all;
  display: block;
}

/* ========================================
   运行按钮
   ======================================== */
.run-btn {
  padding: 10px 24px !important;
  border-radius: var(--radius-lg) !important;
  font-weight: 500;
}

/* ========================================
   示例任务
   ======================================== */
.examples-section {
  animation: panelFade 0.5s ease-out 0.2s both;
}

.examples-label {
  color: var(--text-secondary);
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.example-card {
  cursor: pointer;
  border: 1px solid var(--border-light);
  border-radius: var(--radius-xl);
  
  &:hover {
    border-color: var(--brand);
    box-shadow: var(--shadow-md), 0 0 0 1px var(--brand-light);
  }
  
  &:focus {
    outline: none;
    border-color: var(--brand);
    box-shadow: 0 0 0 3px var(--brand-light);
  }
}

.example-card-text {
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  color: var(--text-body);
}

/* ========================================
   动画
   ======================================== */
@keyframes heroFade {
  from {
    opacity: 0;
    transform: translateY(-12px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@keyframes panelFade {
  from {
    opacity: 0;
    transform: translateY(16px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}
</style>

<style lang="scss">
/* 数据库选择下拉菜单（挂载到 body）展示完整数据库名 */
.database-picker-menu.el-dropdown-menu {
  min-width: 280px;

  .el-dropdown-menu__item {
    white-space: normal;
    word-break: break-all;
  }
}
</style>

