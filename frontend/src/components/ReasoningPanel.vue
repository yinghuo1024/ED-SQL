<template>
  <div class="reasoning-panel" v-if="hasReasoningData || thinkContent">
    <!-- 折叠触发器 -->
    <button type="button" class="rp-trigger" @click="expanded = !expanded">
      <span class="rp-trigger-left">
        <span class="rp-brain">&#x1F9E0;</span>
        <span>系统思考过程</span>
        <span v-if="executionStatus" class="rp-status-badge" :class="'rp-status-' + executionStatus">
          {{ statusLabel }}
        </span>
      </span>
      <el-icon class="rp-chevron" :class="{ 'rp-chevron-open': expanded }"><ArrowRight /></el-icon>
    </button>

    <transition name="rp-expand">
      <div v-show="expanded" class="rp-body">
        <!-- 执行摘要条 -->
        <div class="rp-summary-bar" v-if="finalStatus || rounds.length > 0">
          <span class="rp-summary-item">
            <span class="rp-summary-label">轮次</span>
            <span class="rp-summary-value">{{ currentRound }}</span>
          </span>
          <span class="rp-summary-item">
            <span class="rp-summary-label">工具调用</span>
            <span class="rp-summary-value">{{ toolCallCount }}</span>
          </span>
          <span class="rp-summary-item">
            <span class="rp-summary-label">执行状态</span>
            <span class="rp-summary-value" :class="'rp-exec-' + executionStatus">{{ statusLabel }}</span>
          </span>
          <span v-if="finalStatus?.stop_reason" class="rp-summary-item">
            <span class="rp-summary-label">终止原因</span>
            <span class="rp-summary-value">{{ stopReasonLabel }}</span>
          </span>
        </div>

        <!-- 视图切换 -->
        <div class="rp-tabs">
          <button
            class="rp-tab" :class="{ 'rp-tab-active': activeTab === 'steps' }"
            @click="activeTab = 'steps'"
          >步骤视图</button>
          <button
            class="rp-tab" :class="{ 'rp-tab-active': activeTab === 'raw' }"
            @click="activeTab = 'raw'"
          >开发者视图</button>
        </div>

        <!-- 步骤视图 -->
        <div v-if="activeTab === 'steps'" class="rp-steps-view">
          <div v-if="rounds.length === 0" class="rp-empty">
            <span v-if="executionStatus === 'running'" class="rp-loading-text">
              <span class="rp-dot-pulse"></span> 正在分析中...
            </span>
            <span v-else class="rp-empty-text">暂无执行步骤</span>
          </div>

          <div v-for="round in rounds" :key="round.roundNumber" class="rp-round">
            <div class="rp-round-header">
              <span class="rp-round-title">Round {{ round.roundNumber }}</span>
              <span class="rp-round-badge" :class="'rp-badge-' + round.status">
                {{ roundStatusIcon(round.status) }} {{ roundStatusText(round.status) }}
              </span>
            </div>
            <div class="rp-round-body">
              <div v-for="(step, si) in round.steps" :key="si" class="rp-step">
                <!-- 收起状态：仅显示工具名 -->
                <div class="rp-step-header" @click="toggleStep(round.roundNumber, si)">
                  <div class="rp-step-left">
                    <span class="rp-step-icon">{{ stepIcon(step.step_type) }}</span>
                    <span class="rp-step-title">{{ stepDisplayName(step) }}</span>
                    <span class="rp-step-badge" :class="'rp-badge-' + step.status">
                      {{ stepStatusIcon(step.status) }}
                    </span>
                  </div>
                  <el-icon class="rp-step-chevron" :class="{ 'rp-step-chevron-open': isStepOpen(round.roundNumber, si) }">
                    <ArrowRight />
                  </el-icon>
                </div>

                <!-- 展开状态：所有详情 -->
                <transition name="rp-expand">
                  <div v-if="isStepOpen(round.roundNumber, si)" class="rp-step-body">
                    <div class="rp-step-objective">{{ stepObjective(step.step_type) }}</div>

                    <!-- 关键结果摘要 -->
                    <div class="rp-step-summary" v-if="step.output_summary">
                      <!-- 模式检索 -->
                      <template v-if="step.step_type === 'schema_linking'">
                        <div class="rp-kv"><span class="rp-k">候选表数</span><span class="rp-v">{{ step.output_summary.candidate_tables ?? '-' }}</span></div>
                        <div class="rp-kv"><span class="rp-k">候选字段数</span><span class="rp-v">{{ step.output_summary.candidate_columns ?? '-' }}</span></div>
                        <div v-if="step.output_summary.top_columns?.length" class="rp-kv rp-kv-wide">
                          <span class="rp-k">关键字段</span>
                          <span class="rp-v rp-tags">
                            <span v-for="col in step.output_summary.top_columns" :key="col" class="rp-tag">{{ col }}</span>
                          </span>
                        </div>
                      </template>

                      <!-- SQL 生成 -->
                      <template v-if="step.step_type === 'sql_generation' && step.output_summary.sql">
                        <div class="rp-sql-block">
                          <div class="rp-sql-bar">
                            <span class="rp-sql-label">生成的 SQL</span>
                            <button class="rp-copy-btn" @click.stop="copyText(step.output_summary.sql as string)">复制</button>
                          </div>
                          <pre class="rp-sql-code"><code>{{ step.output_summary.sql }}</code></pre>
                        </div>
                      </template>

                      <!-- SQL 校验 -->
                      <template v-if="step.step_type === 'sql_validation'">
                        <div class="rp-kv">
                          <span class="rp-k">校验结果</span>
                          <span class="rp-v" :class="step.output_summary.is_valid ? 'rp-text-success' : 'rp-text-fail'">
                            {{ step.output_summary.is_valid ? '通过' : '未通过' }}
                          </span>
                        </div>
                        <div v-if="!step.output_summary.is_valid && step.output_summary.issues?.length" class="rp-kv rp-kv-wide">
                          <span class="rp-k">原因</span>
                          <span class="rp-v">{{ (step.output_summary.issues as string[]).join('；') }}</span>
                        </div>
                      </template>

                      <!-- SQL 执行 -->
                      <template v-if="step.step_type === 'sql_execution'">
                        <div class="rp-kv">
                          <span class="rp-k">执行状态</span>
                          <span class="rp-v" :class="step.output_summary.success ? 'rp-text-success' : 'rp-text-fail'">
                            {{ step.output_summary.success ? '成功' : '失败' }}
                          </span>
                        </div>
                        <div v-if="step.output_summary.success" class="rp-kv">
                          <span class="rp-k">返回行数</span>
                          <span class="rp-v">{{ step.output_summary.rows ?? 0 }}</span>
                        </div>
                        <div v-if="step.output_summary.error" class="rp-kv rp-kv-wide">
                          <span class="rp-k">错误信息</span>
                          <span class="rp-v rp-text-fail">{{ step.output_summary.error }}</span>
                        </div>
                        <div v-if="step.output_summary.preview" class="rp-preview-block">
                          <span class="rp-k">数据预览 (Top 3)</span>
                          <pre class="rp-preview-code"><code>{{ formatPreview(step.output_summary.preview) }}</code></pre>
                        </div>
                      </template>
                    </div>

                    <!-- 工具调用明细（折叠 JSON） -->
                    <div v-if="step.tool_name || step.input_summary || step.raw_output" class="rp-tool-card">
                      <div class="rp-tool-row" v-if="step.tool_name">
                        <span class="rp-tool-label">Tool</span>
                        <code class="rp-tool-code">{{ step.tool_name }}</code>
                      </div>
                      <div v-if="step.input_summary" class="rp-tool-section">
                        <div class="rp-tool-section-bar">
                          <span class="rp-tool-label">输入</span>
                          <button class="rp-copy-btn" @click.stop="copyText(JSON.stringify(step.input_summary, null, 2))">复制</button>
                        </div>
                        <button class="rp-json-toggle" @click.stop="toggleJson(round.roundNumber, si, 'input')">
                          {{ isJsonOpen(round.roundNumber, si, 'input') ? '▾ 收起' : '▸ 展开 JSON' }}
                        </button>
                        <pre v-if="isJsonOpen(round.roundNumber, si, 'input')" class="rp-json-code"><code>{{ JSON.stringify(step.input_summary, null, 2) }}</code></pre>
                      </div>
                      <div v-if="step.output_summary" class="rp-tool-section">
                        <div class="rp-tool-section-bar">
                          <span class="rp-tool-label">输出</span>
                          <button class="rp-copy-btn" @click.stop="copyText(JSON.stringify(step.output_summary, null, 2))">复制</button>
                        </div>
                        <button class="rp-json-toggle" @click.stop="toggleJson(round.roundNumber, si, 'output')">
                          {{ isJsonOpen(round.roundNumber, si, 'output') ? '▾ 收起' : '▸ 展开 JSON' }}
                        </button>
                        <pre v-if="isJsonOpen(round.roundNumber, si, 'output')" class="rp-json-code"><code>{{ JSON.stringify(step.output_summary, null, 2) }}</code></pre>
                      </div>
                      <div v-if="step.raw_output" class="rp-tool-section">
                        <div class="rp-tool-section-bar">
                          <span class="rp-tool-label">原始输出</span>
                          <button class="rp-copy-btn" @click.stop="copyText(step.raw_output!)">复制</button>
                        </div>
                        <button class="rp-json-toggle" @click.stop="toggleJson(round.roundNumber, si, 'raw')">
                          {{ isJsonOpen(round.roundNumber, si, 'raw') ? '▾ 收起' : '▸ 展开' }}
                        </button>
                        <pre v-if="isJsonOpen(round.roundNumber, si, 'raw')" class="rp-json-code"><code>{{ step.raw_output }}</code></pre>
                      </div>
                    </div>
                  </div>
                </transition>
              </div>
            </div>
          </div>
        </div>

        <!-- 开发者视图 -->
        <div v-if="activeTab === 'raw'" class="rp-raw-view">
          <div v-if="thinkContent" class="rp-raw-content" v-html="renderRawContent(thinkContent)"></div>
          <div v-else class="rp-empty"><span class="rp-empty-text">暂无日志</span></div>
        </div>
      </div>
    </transition>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { ArrowRight } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import type { ReasoningStepEvent } from '@/api/chat'

interface RoundData {
  roundNumber: number
  status: 'running' | 'success' | 'fail' | 'corrected'
  steps: ReasoningStepEvent[]
}

const props = defineProps<{
  steps: ReasoningStepEvent[]
  thinkContent: string
  isCompleted?: boolean
}>()

const expanded = ref(false)
const defaultTab = computed<'steps' | 'raw'>(() => {
  if (props.steps.length > 0) return 'steps'
  if (props.isCompleted && props.thinkContent) return 'raw'
  return 'steps'
})
const activeTab = ref<'steps' | 'raw'>(defaultTab.value)
watch(defaultTab, (v) => { activeTab.value = v })
const openSteps = ref<Record<string, boolean>>({})
const openJsons = ref<Record<string, boolean>>({})

const TOOL_LABELS: Record<string, string> = {
  schema_linker_tool: '模式链接',
  sql_generator_tool: 'SQL 生成',
  explore_column_values: '列值探索',
}

const hasReasoningData = computed(() => props.steps && props.steps.length > 0)

const displaySteps = computed(() =>
  props.steps.filter(s => s.step_type !== 'round_start' && s.step_type !== 'final_status'),
)

const finalStatus = computed(() =>
  props.steps.find(s => s.step_type === 'final_status') ?? null,
)

const currentRound = computed(() => {
  if (finalStatus.value?.total_rounds) return finalStatus.value.total_rounds
  const roundsInSteps = displaySteps.value.map((s) => s.round ?? 0).filter((r) => r > 0)
  return roundsInSteps.length ? Math.max(...roundsInSteps) : 0
})

const toolCallCount = computed(() => {
  if (finalStatus.value?.total_tool_calls != null) return finalStatus.value.total_tool_calls
  return displaySteps.value.filter(s =>
    s.step_type === 'schema_linking' || s.step_type === 'sql_generation',
  ).length
})

const executionStatus = computed<'running' | 'success' | 'fail' | ''>(() => {
  if (finalStatus.value) return finalStatus.value.status === 'success' ? 'success' : 'fail'
  if (props.steps.length === 0) {
    if (props.isCompleted) return ''
    return 'running'
  }
  const last = displaySteps.value[displaySteps.value.length - 1]
  if (last?.status === 'fail') return 'fail'
  if (props.isCompleted) return 'success'
  return 'running'
})

const statusLabel = computed(() => {
  if (!executionStatus.value) return ''
  const map: Record<string, string> = { running: '运行中', success: '成功', fail: '失败' }
  return map[executionStatus.value] || ''
})

const stopReasonLabel = computed(() => {
  const map: Record<string, string> = {
    planner_stop: 'Planner 终止',
    max_turns: '达到最大轮次',
    manual: '手动停止',
  }
  return map[finalStatus.value?.stop_reason || ''] || finalStatus.value?.stop_reason || ''
})

const rounds = computed<RoundData[]>(() => {
  const roundMap: Record<number, RoundData> = {}
  for (const step of displaySteps.value) {
    const rn = step.round ?? 0
    if (rn === 0) continue
    if (!roundMap[rn]) {
      roundMap[rn] = { roundNumber: rn, status: 'running', steps: [] }
    }
    roundMap[rn].steps.push(step)
  }
  const sortedRounds = Object.values(roundMap).sort((a, b) => a.roundNumber - b.roundNumber)
  for (let i = 0; i < sortedRounds.length; i++) {
    const round = sortedRounds[i]
    const hasFail = round.steps.some(s => s.status === 'fail')
    const allDone = round.steps.every(s => s.status === 'success' || s.status === 'fail')
    const hasNextRound = i < sortedRounds.length - 1
    const isDone = allDone && (hasNextRound || finalStatus.value)
    if (hasFail && hasNextRound) {
      round.status = 'corrected'
    } else if (hasFail && isDone) {
      round.status = 'fail'
    } else if (isDone) {
      round.status = 'success'
    }
  }
  return sortedRounds
})

function stepIcon(type: string): string {
  const map: Record<string, string> = {
    schema_linking: '\uD83D\uDD0D',
    sql_generation: '\u2699\uFE0F',
    sql_validation: '\uD83D\uDEE1\uFE0F',
    sql_execution: '\u25B6\uFE0F',
  }
  return map[type] || '\u2022'
}

function stepDisplayName(step: ReasoningStepEvent): string {
  if (step.tool_name) return TOOL_LABELS[step.tool_name] || step.tool_name
  const map: Record<string, string> = {
    schema_linking: '模式检索',
    sql_generation: 'SQL 生成',
    sql_validation: 'SQL 校验',
    sql_execution: 'SQL 执行',
  }
  return map[step.step_type] || step.step_type
}

function stepObjective(type: string): string {
  const map: Record<string, string> = {
    schema_linking: '识别与问题相关的表与字段',
    sql_generation: '根据模式和意图生成 SQL 查询',
    sql_validation: '校验 SQL 语法与安全性',
    sql_execution: '在数据库中执行 SQL 并获取结果',
  }
  return map[type] || ''
}

function stepStatusIcon(status: string): string {
  const map: Record<string, string> = { running: '⏳', success: '✓', fail: '✗', pending: '…' }
  return map[status] || ''
}

function roundStatusIcon(status: string): string {
  const map: Record<string, string> = {
    running: '\u23F3', success: '\u2705', fail: '\u274C', corrected: '\u26A0\uFE0F',
  }
  return map[status] || ''
}

function roundStatusText(status: string): string {
  const map: Record<string, string> = {
    running: '进行中', success: '成功', fail: '失败', corrected: '已修正',
  }
  return map[status] || status
}

function toggleStep(round: number, idx: number) {
  const key = `${round}-${idx}`
  openSteps.value[key] = !openSteps.value[key]
  openSteps.value = { ...openSteps.value }
}

function isStepOpen(round: number, idx: number): boolean {
  return !!openSteps.value[`${round}-${idx}`]
}

function toggleJson(round: number, idx: number, kind: string) {
  const key = `${round}-${idx}-${kind}`
  openJsons.value[key] = !openJsons.value[key]
  openJsons.value = { ...openJsons.value }
}

function isJsonOpen(round: number, idx: number, kind: string): boolean {
  return !!openJsons.value[`${round}-${idx}-${kind}`]
}

function formatPreview(preview: unknown): string {
  if (!preview) return ''
  try { return JSON.stringify(preview, null, 2) }
  catch { return String(preview) }
}

function copyText(text: string) {
  navigator.clipboard.writeText(text).then(
    () => ElMessage.success('已复制到剪贴板'),
    () => ElMessage.error('复制失败'),
  )
}

function renderRawContent(content: string): string {
  if (!content) return ''
  return content
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/\n/g, '<br>')
}
</script>

<style lang="scss" scoped>
.reasoning-panel {
  border-radius: var(--radius-lg);
  border: 1px solid var(--border-light);
  overflow: hidden;
  background: var(--bg-secondary);
  margin-bottom: 12px;
}

.rp-trigger {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 14px;
  font-size: 13px;
  font-weight: 500;
  color: var(--text-secondary);
  background: transparent;
  border: none;
  cursor: pointer;
  transition: all 0.2s;
  &:hover { background: var(--bg-hover); color: var(--brand); }
}

.rp-trigger-left {
  display: flex;
  align-items: center;
  gap: 8px;
}

.rp-brain { font-size: 15px; }

.rp-chevron { transition: transform 0.25s ease; }
.rp-chevron-open { transform: rotate(90deg); }

.rp-status-badge {
  font-size: 11px;
  padding: 1px 8px;
  border-radius: var(--radius-full);
  font-weight: 500;
}
.rp-status-running { background: #dbeafe; color: #2563eb; }
.rp-status-success { background: #dcfce7; color: #16a34a; }
.rp-status-fail    { background: #fee2e2; color: #dc2626; }

.rp-expand-enter-active,
.rp-expand-leave-active { transition: opacity 0.2s ease; }
.rp-expand-enter-from,
.rp-expand-leave-to { opacity: 0; }

.rp-body { padding: 0 14px 14px; }

/* 执行摘要 */
.rp-summary-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  padding: 10px 14px;
  background: var(--bg-tertiary);
  border-radius: var(--radius-md);
  margin-bottom: 12px;
}

.rp-summary-item { display: flex; align-items: center; gap: 4px; font-size: 12px; }
.rp-summary-label { color: var(--text-muted); }
.rp-summary-value { color: var(--text-title); font-weight: 600; }
.rp-exec-running { color: #2563eb; }
.rp-exec-success { color: #16a34a; }
.rp-exec-fail    { color: #dc2626; }

/* Tabs */
.rp-tabs {
  display: flex;
  gap: 2px;
  margin-bottom: 12px;
  background: var(--bg-tertiary);
  border-radius: var(--radius-md);
  padding: 3px;
}

.rp-tab {
  flex: 1;
  padding: 6px 12px;
  font-size: 12px;
  font-weight: 500;
  color: var(--text-secondary);
  background: transparent;
  border: none;
  border-radius: var(--radius-sm);
  cursor: pointer;
  transition: all 0.2s;
  &:hover { color: var(--text-title); }
}

.rp-tab-active {
  background: var(--bg-card);
  color: var(--brand);
  box-shadow: var(--shadow-sm);
}

/* Empty */
.rp-empty { padding: 24px 0; text-align: center; }
.rp-empty-text { color: var(--text-muted); font-size: 13px; }
.rp-loading-text {
  color: var(--brand);
  font-size: 13px;
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.rp-dot-pulse {
  display: inline-block;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--brand);
  animation: rpPulse 1s ease-in-out infinite;
}

@keyframes rpPulse {
  0%, 100% { opacity: 0.3; transform: scale(0.8); }
  50% { opacity: 1; transform: scale(1.2); }
}

/* Round */
.rp-round {
  border: 1px solid var(--border-light);
  border-radius: var(--radius-md);
  overflow: hidden;
  margin-bottom: 10px;
  background: var(--bg-card);
  &:last-child { margin-bottom: 0; }
}

.rp-round-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 14px;
  background: var(--bg-secondary);
  border-bottom: 1px solid var(--border-light);
}

.rp-round-title { font-size: 13px; font-weight: 600; color: var(--text-title); }

.rp-round-badge,
.rp-step-badge {
  font-size: 11px;
  padding: 1px 8px;
  border-radius: var(--radius-full);
  font-weight: 500;
}

.rp-badge-running  { background: #dbeafe; color: #2563eb; }
.rp-badge-success  { background: #dcfce7; color: #16a34a; }
.rp-badge-fail     { background: #fee2e2; color: #dc2626; }
.rp-badge-corrected { background: #fef3c7; color: #d97706; }

.rp-round-body { padding: 8px 10px; }

/* Step card - 默认只显示一行工具名 */
.rp-step {
  border: 1px solid var(--border-light);
  border-radius: var(--radius-sm);
  margin-bottom: 6px;
  overflow: hidden;
  background: var(--bg-card);
  &:last-child { margin-bottom: 0; }
}

.rp-step-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 7px 12px;
  cursor: pointer;
  transition: background 0.15s;
  user-select: none;
  &:hover { background: var(--bg-hover); }
}

.rp-step-left {
  display: flex;
  align-items: center;
  gap: 6px;
}

.rp-step-icon { font-size: 13px; }
.rp-step-title { font-size: 13px; font-weight: 500; color: var(--text-title); }

.rp-step-chevron {
  font-size: 11px;
  color: var(--text-muted);
  transition: transform 0.2s ease;
}
.rp-step-chevron-open { transform: rotate(90deg); }

/* Step body (展开内容) */
.rp-step-body {
  padding: 0 12px 10px;
  border-top: 1px solid var(--border-light);
}

.rp-step-objective {
  padding: 8px 0 6px;
  font-size: 11px;
  color: var(--text-muted);
}

.rp-step-summary { padding-bottom: 6px; }

.rp-kv {
  display: flex;
  align-items: baseline;
  gap: 8px;
  margin-bottom: 4px;
  font-size: 12px;
}

.rp-kv-wide { flex-direction: column; gap: 2px; }

.rp-k { color: var(--text-muted); white-space: nowrap; min-width: 72px; }
.rp-v { color: var(--text-body); word-break: break-all; }

.rp-text-success { color: #16a34a; font-weight: 500; }
.rp-text-fail    { color: #dc2626; font-weight: 500; }

.rp-tags { display: flex; flex-wrap: wrap; gap: 4px; }

.rp-tag {
  display: inline-block;
  padding: 1px 8px;
  font-size: 11px;
  background: var(--brand-light);
  color: var(--brand);
  border-radius: var(--radius-full);
}

/* SQL 块 */
.rp-sql-block { margin-top: 4px; }

.rp-sql-bar,
.rp-tool-section-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 4px;
}

.rp-sql-label,
.rp-tool-label { font-size: 11px; color: var(--text-muted); font-weight: 500; }

.rp-copy-btn {
  font-size: 11px;
  color: var(--brand);
  background: transparent;
  border: 1px solid var(--brand-light);
  padding: 2px 8px;
  border-radius: var(--radius-sm);
  cursor: pointer;
  transition: all 0.15s;
  &:hover { background: var(--brand-light); }
}

.rp-sql-code,
.rp-preview-code,
.rp-json-code {
  background: #1e293b;
  color: #e2e8f0;
  padding: 10px 12px;
  border-radius: var(--radius-sm);
  font-size: 12px;
  line-height: 1.5;
  overflow-x: auto;
  margin: 0;
  white-space: pre-wrap;
  word-break: break-all;
  code {
    background: transparent;
    padding: 0;
    color: inherit;
    font-size: inherit;
  }
}

.rp-preview-block { margin-top: 6px; }

/* Tool card */
.rp-tool-card {
  border: 1px solid var(--border-light);
  border-radius: var(--radius-sm);
  padding: 10px 12px;
  margin-top: 8px;
  background: var(--bg-secondary);
}

.rp-tool-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 6px;
  font-size: 12px;
}

.rp-tool-code {
  background: var(--bg-tertiary);
  padding: 1px 6px;
  border-radius: var(--radius-sm);
  font-size: 11px;
  color: var(--text-body);
}

.rp-tool-section { margin-top: 8px; }

.rp-json-toggle {
  font-size: 11px;
  color: var(--text-muted);
  background: transparent;
  border: none;
  cursor: pointer;
  padding: 2px 0;
  &:hover { color: var(--brand); }
}

/* Raw view */
.rp-raw-view { max-height: 400px; overflow-y: auto; }

.rp-raw-content {
  font-size: 12px;
  line-height: 1.7;
  color: var(--text-muted);
  white-space: pre-wrap;
  word-break: break-word;
  padding: 4px 0;
}
</style>
