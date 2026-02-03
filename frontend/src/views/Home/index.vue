<template>
  <div class="home-page min-h-full flex flex-col">
    <!-- Hero -->
    <section class="hero-section pt-12 pb-8 text-center">
      <h1 class="hero-title text-[var(--text-title)] font-semibold tracking-tight">
        Hi, I'm ED-SQL
      </h1>
      <p class="hero-subtitle text-[var(--text-body)] max-w-xl mx-auto mt-3 leading-relaxed">
        Ask data questions in natural language. The agent will understand your schema, generate SQL, execute queries, and produce insights automatically.
      </p>
    </section>

    <!-- 核心输入区：任务定义面板 -->
    <section class="task-panel-section flex-1 flex flex-col items-center px-4 pb-6">
      <div class="task-panel task-panel-shadow rounded-xl bg-white border border-[var(--border-light)] w-full max-w-2xl overflow-hidden">
        <div class="task-panel-body p-5">
          <el-input
            v-model="taskInput"
            type="textarea"
            :autosize="{ minRows: 5, maxRows: 12 }"
            placeholder="Describe your data question or analysis task…"
            class="task-input"
            @keydown="handleInputKeydown"
          />
        </div>
        <div class="task-panel-footer flex flex-wrap items-center gap-3 px-5 py-4 bg-[var(--fill-quaternary)]/50 border-t border-[var(--border-light)]">
          <el-select
            v-model="selectedDatabase"
            class="dataset-select w-[180px]"
            placeholder="选择数据集"
            size="default"
            @visible-change="(open: boolean) => open && loadDatasources()"
          >
            <el-option
              v-for="db in availableDatabases"
              :key="db.name"
              :label="db.label"
              :value="db.name"
            />
          </el-select>
          <el-select
            v-model="selectedAgent"
            class="agent-select flex-1 min-w-[160px]"
            placeholder="智能体"
            size="default"
          >
            <el-option
              v-for="a in agentOptions"
              :key="a.value"
              :label="a.label"
              :value="a.value"
            />
          </el-select>
          <el-button
            type="primary"
            class="run-analysis-btn !bg-[var(--brand)] hover:!bg-[var(--brand-hover)]"
            :icon="Promotion"
            :loading="running"
            @click="runAnalysis"
          >
            运行分析
          </el-button>
        </div>
      </div>
    </section>

    <!-- 示例任务 -->
    <section class="examples-section w-full max-w-2xl mx-auto px-4 pb-16">
      <p class="examples-label text-sm text-[var(--text-muted)] mb-3">示例任务</p>
      <div class="examples-grid grid gap-3 grid-cols-1 sm:grid-cols-2">
        <button
          v-for="ex in exampleTasks"
          :key="ex.text"
          type="button"
          class="example-card rounded-xl border border-[var(--border-light)] bg-white p-4 text-left transition-all hover:border-[var(--brand)]/40 hover:shadow-md focus:outline-none focus:ring-2 focus:ring-[var(--brand)]/20"
          @click="taskInput = ex.text"
        >
          <span class="example-card-text text-[var(--text-body)] text-sm leading-snug">{{ ex.text }}</span>
        </button>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useChatStore } from '@/stores/chat'
import { getDataSources } from '@/api/datasource'
import { Promotion } from '@element-plus/icons-vue'

const router = useRouter()
const chatStore = useChatStore()

const taskInput = ref('')
const selectedAgent = ref('nl2sql')
const selectedDatabase = ref('')
const running = ref(false)

const availableDatabases = computed(() => chatStore.availableDatabases)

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
      if (!selectedDatabase.value) selectedDatabase.value = list[0].name
    }
  } catch {
    // 保留默认列表
  }
}

const agentOptions = [
  { label: 'NL2SQL 智能体', value: 'nl2sql' },
  { label: '分析报告智能体', value: 'agent' },
]

const exampleTasks = [
  { text: '分析 2023 年各区域的月度销售趋势' },
  { text: '对比产品更新前后的用户留存情况' },
  { text: '统计各风险等级的客户数量及占比' },
  { text: '找出近 30 天复购率最高的商品品类' },
]

// 多行：Shift+Enter 换行，Enter 提交（可选，与 Run 一致）
function handleInputKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    runAnalysis()
  }
}

function runAnalysis() {
  const question = taskInput.value?.trim()
  if (!question) return
  if (availableDatabases.value.length > 0 && !selectedDatabase.value) {
    selectedDatabase.value = availableDatabases.value[0].name
  }
  const db = availableDatabases.value.find((d) => d.name === selectedDatabase.value)
  if (db) {
    chatStore.setDatabase(db.name, db.id)
  }
  chatStore.setChatMode(selectedAgent.value as 'agent' | 'nl2sql')
  running.value = true
  router.push({ path: '/chat', query: { q: question } })
  running.value = false
}

watch(
  availableDatabases,
  (list) => {
    if (list.length > 0 && !selectedDatabase.value) selectedDatabase.value = list[0].name
  },
  { immediate: true }
)
watch(
  () => chatStore.currentDatabase,
  (name) => {
    if (name) selectedDatabase.value = name
  },
  { immediate: true }
)

onMounted(() => {
  loadDatasources()
})
</script>

<style lang="scss" scoped>
.home-page {
  background: var(--content-bg);
}

.hero-section {
  animation: heroFade 0.4s ease-out;
}

.hero-title {
  font-size: clamp(1.75rem, 4vw, 2.25rem);
}

.hero-subtitle {
  font-size: 0.9375rem;
  color: var(--text-body);
}

.task-panel-section {
  animation: panelFade 0.4s ease-out 0.08s both;
}

.task-panel-shadow {
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04), 0 6px 16px rgba(0, 0, 0, 0.06);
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
  line-height: 1.55;
  resize: none;
}
.task-panel :deep(.task-input .el-textarea__inner::placeholder) {
  color: var(--text-muted);
}

.dataset-select :deep(.el-input__wrapper) {
  box-shadow: 0 0 0 1px var(--border-light);
  border-radius: 8px;
  background: #fff;
}

.agent-select :deep(.el-input__wrapper) {
  box-shadow: 0 0 0 1px var(--border-light);
  border-radius: 8px;
  background: #fff;
}

.examples-section {
  animation: panelFade 0.4s ease-out 0.15s both;
}

.example-card-text {
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

@keyframes heroFade {
  from {
    opacity: 0;
    transform: translateY(-6px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@keyframes panelFade {
  from {
    opacity: 0;
    transform: translateY(10px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}
</style>
