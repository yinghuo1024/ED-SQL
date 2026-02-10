<template>
  <div class="chat-container h-full flex flex-col">
    <!-- 顶部栏 -->
    <div class="chat-header flex-shrink-0 h-14 px-6 flex items-center justify-between">
      <el-dropdown trigger="click" @command="handleDatabaseSelect">
        <span class="database-dropdown-trigger">
          {{ currentDatabaseLabel }}
          <el-icon class="el-icon--right"><ArrowDown /></el-icon>
        </span>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item
              v-for="db in chatStore.availableDatabases"
              :key="db.id ?? db.name"
              :command="db"
              :class="{ 'is-active': chatStore.currentDatabase === db.name }"
            >
              {{ db.label }}
            </el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
      <button
        class="chat-header-new-btn"
        @click="handleNewChat"
        :disabled="chatStore.isLoading"
      >
        新对话
      </button>
    </div>

    <!-- 消息区域 -->
    <div class="chat-messages flex-1 overflow-y-auto" ref="messagesContainer">
      <div class="messages-inner max-w-3xl mx-auto px-4 sm:px-6 py-6 sm:py-8">
        <!-- 空状态 -->
        <div
          v-if="chatStore.messages.length === 0 && chatStore.currentDatabase === 'financial_asset_management'"
          class="empty-chatgpt flex flex-col items-center pt-12 sm:pt-16 pb-8"
        >
          <h1 class="text-2xl sm:text-3xl font-bold mb-2 sm:mb-3 empty-title">今天我能帮您做什么？</h1>
          <p class="mb-8 sm:mb-10 text-sm sm:text-base empty-subtitle">选择一个问题开始，或在下方输入您的问题</p>
          <div class="suggestions flex flex-wrap justify-center gap-2 sm:gap-3 max-w-2xl px-2">
            <button
              v-for="(question, index) in recommendedQuestions"
              :key="index"
              class="suggestion-chip"
              @click="handleQuestionClick(question)"
            >
              {{ question }}
            </button>
          </div>
        </div>

        <div
          v-else-if="chatStore.messages.length === 0"
          class="empty-state flex flex-col items-center justify-center py-16 sm:py-24 px-4"
        >
          <h2 class="text-lg sm:text-xl font-semibold mb-2 empty-title">开始您的数据分析</h2>
          <p class="text-sm empty-subtitle text-center">请先选择数据库，然后输入您的问题</p>
        </div>

        <!-- 消息列表 -->
        <template v-else>
          <div
            v-for="(message, index) in chatStore.messages"
            :key="message.id"
            class="message-block"
            :class="message.role === 'user' ? 'message-user' : 'message-assistant'"
          >
            <div class="message-row flex gap-3 sm:gap-4 max-w-3xl" :class="{ 'flex-row-reverse': message.role === 'user' }">
              <!-- 头像 -->
              <div
                class="avatar flex-shrink-0 w-8 h-8 sm:w-9 sm:h-9 rounded-xl flex items-center justify-center"
                :class="message.role === 'user' ? 'avatar-user' : 'avatar-assistant'"
              >
                <el-icon :size="15" class="text-white sm:scale-100 scale-90">
                  <UserFilled v-if="message.role === 'user'" />
                  <Service v-else />
                </el-icon>
              </div>
              <!-- 内容 -->
              <div class="message-body flex-1 min-w-0" :class="{ 'flex flex-col items-end': message.role === 'user' }">
                <div
                  class="message-bubble text-[15px] leading-relaxed"
                  :class="message.role === 'user' ? 'bubble-user' : 'bubble-assistant'"
                >
                  <!-- 思考内容 -->
                  <div
                    v-if="message.role === 'assistant' && getThinkContent(message)"
                    class="think-block mb-4"
                  >
                    <button
                      type="button"
                      class="think-header"
                      @click="toggleThink(message.id)"
                    >
                      <span class="flex items-center gap-2">
                        <el-icon class="transition-transform duration-200" :class="{ 'rotate-90': thinkExpanded[message.id] }">
                          <ArrowRight />
                        </el-icon>
                        <span>思考过程</span>
                      </span>
                    </button>
                    <transition name="think-expand">
                      <div v-show="thinkExpanded[message.id]" class="think-body">
                        <div
                          class="think-content"
                          v-html="renderThinkContent(getThinkContent(message))"
                        ></div>
                      </div>
                    </transition>
                  </div>
                  <div
                    v-if="getDisplayContent(message)"
                    class="message-text markdown-content"
                    v-html="renderMarkdown(getDisplayContent(message))"
                  ></div>
                  <!-- 加载中：仅在最有一条助手消息且无内容时显示，避免出现两个头像 -->
                  <div
                    v-if="message.role === 'assistant' && isLastMessage(index) && chatStore.isLoading"
                    class="flex items-center gap-1.5 py-1"
                  >
                    <span class="loading-dot"></span>
                    <span class="loading-dot"></span>
                    <span class="loading-dot"></span>
                  </div>
                </div>
                <div class="message-meta flex items-center gap-2 mt-1.5" :class="{ 'flex-row-reverse': message.role === 'user' }">
                  <span class="text-xs message-time">{{ formatTime(message.timestamp) }}</span>
                </div>
              </div>
            </div>
          </div>
        </template>
      </div>
    </div>

    <!-- 输入区 -->
    <div class="chat-input flex-shrink-0 px-4 py-4 sm:py-5">
      <div class="max-w-3xl mx-auto">
        <div class="input-wrapper">
          <div class="input-inner flex items-end gap-3 p-3 sm:p-4">
            <div class="flex-1 min-w-0">
              <el-input
                v-model="inputMessage"
                type="textarea"
                :rows="1"
                :autosize="{ minRows: 1, maxRows: 8 }"
                placeholder="输入问题，按 Enter 发送..."
                :disabled="!chatStore.currentDatabase || chatStore.isLoading"
                @keydown.enter.exact.prevent="handleSendMessage"
                @keydown.enter.shift.exact="() => {}"
                class="chat-textarea"
                resize="none"
              />
              <p v-if="!chatStore.currentDatabase" class="text-xs px-1 pt-2 flex items-center gap-1 warning-text">
                <el-icon><Warning /></el-icon>
                请先选择数据库
              </p>
            </div>
            <el-button
              type="primary"
              :icon="Promotion"
              :disabled="!inputMessage.trim() || !chatStore.currentDatabase || chatStore.isLoading"
              @click="handleSendMessage"
              size="large"
              class="send-btn"
              :loading="chatStore.isLoading"
              circle
            />
          </div>
        </div>
        <div class="mt-2 flex items-center justify-end flex-wrap gap-2 px-1">
          <span class="text-xs hint-text">Shift + Enter 换行</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, nextTick, onMounted, watch, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useChatStore } from '@/stores/chat'
import { sendChatMessageStream, listChatMessages, getChatSession } from '@/api/chat'
import { getDataSources } from '@/api/datasource'
import { marked } from 'marked'
import {
  UserFilled,
  Service,
  Promotion,
  Warning,
  ArrowRight,
  ArrowDown,
} from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'

function extractSqlFromContent(content: string, sqlFromMessage?: string): { sql: string | null; text: string } {
  if (!content) return { sql: sqlFromMessage || null, text: content }
  
  if (sqlFromMessage) {
    const sqlBlockPattern = /```(?:sql)?\s*\n?.*?```/gis
    const text = content.replace(sqlBlockPattern, '').trim()
    return { sql: sqlFromMessage, text }
  }
  
  const sqlBlockPattern = /```(?:sql)?\s*\n?([\s\S]*?)```/gi
  const matches = Array.from(content.matchAll(sqlBlockPattern))
  
  if (matches.length > 0) {
    let sql = matches[matches.length - 1][1].trim()
    const text = content.replace(sqlBlockPattern, '').trim()
    return { sql: sql || null, text }
  }
  
  const openCodeBlockPattern = /```(?:sql)?\s*\n?([\s\S]*)$/i
  const openMatch = content.match(openCodeBlockPattern)
  if (openMatch) {
    let sql = openMatch[1].trim()
    if (sql.endsWith(';')) {
      const text = content.replace(openCodeBlockPattern, '').trim()
      return { sql, text }
    }
    const semicolonPos = sql.lastIndexOf(';')
    if (semicolonPos > 0) {
      sql = sql.substring(0, semicolonPos + 1).trim()
      const text = content.replace(openCodeBlockPattern, '').trim()
      return { sql, text }
    }
  }
  
  const sqlKeywords = /(SELECT|INSERT|UPDATE|DELETE|CREATE|DROP|ALTER|WITH)\s+/i
  const match = content.match(sqlKeywords)
  
  if (match) {
    const startPos = match.index || 0
    let sql = content.substring(startPos)
    const semicolonPos = sql.indexOf(';')
    if (semicolonPos > 0) {
      sql = sql.substring(0, semicolonPos + 1)
    } else {
      const nextKeyword = sql.match(/\s+(SELECT|INSERT|UPDATE|DELETE|CREATE|DROP|ALTER|WITH)\s+/i)
      if (nextKeyword && nextKeyword.index && nextKeyword.index > 0) {
        sql = sql.substring(0, nextKeyword.index).trim()
      }
    }
    const text = content.substring(0, startPos).trim()
    return { sql: sql.trim(), text }
  }
  
  return { sql: null, text: content }
}

const getExtractedSql = (message: any): string | null => {
  return extractSqlFromContent(message.content).sql
}

function parseThinkAndMain(content: string): { think: string; main: string } {
  if (!content || typeof content !== 'string') return { think: '', main: '' }
  const thinkOpen = content.indexOf('<think>')
  if (thinkOpen === -1) return { think: '', main: content }
  const thinkClose = content.indexOf('</think>')
  if (thinkClose === -1) {
    const think = content.slice(thinkOpen + 7).trim()
    const main = content.slice(0, thinkOpen).trim()
    return { think, main }
  }
  const think = content.slice(thinkOpen + 7, thinkClose).trim()
  const main = (content.slice(0, thinkOpen) + content.slice(thinkClose + 8)).trim()
  return { think, main }
}

const getDisplayContent = (message: any): string => {
  const { main } = parseThinkAndMain(message.content || '')
  return main
}

const getThinkContent = (message: any): string => {
  const text = message.content || ''
  const { think } = parseThinkAndMain(text)
  return think
}

const thinkExpanded = ref<Record<string, boolean>>({})
function toggleThink(messageId: string) {
  thinkExpanded.value[messageId] = !thinkExpanded.value[messageId]
  thinkExpanded.value = { ...thinkExpanded.value }
}

const renderThinkContent = (content: string): string => {
  if (!content) return ''
  const escaped = content
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
  return escaped.replace(/\n/g, '<br>')
}

const renderMarkdown = (content: string): string => {
  if (!content) return ''
  
  try {
    marked.setOptions({
      breaks: true,
      gfm: true,
    })
    
    return marked.parse(content)
  } catch (error) {
    console.error('Markdown rendering error:', error)
    return content.replace(/</g, '&lt;').replace(/>/g, '&gt;')
  }
}

const route = useRoute()
const router = useRouter()
const chatStore = useChatStore()
const inputMessage = ref('')
const messagesContainer = ref<HTMLElement>()
let cancelStream: (() => void) | null = null

const currentDatabaseLabel = computed(() => {
  if (!chatStore.currentDatabase) return '默认数据库'
  const db = chatStore.availableDatabases.find((d: any) => d.name === chatStore.currentDatabase)
  return db?.label || chatStore.currentDatabase || '默认数据库'
})

const handleDatabaseChange = (value: string) => {
  chatStore.setDatabase(value)
}

const handleDatabaseSelect = (db: { name: string; label: string; id?: number }) => {
  chatStore.setDatabase(db.name, db.id)
}

const isLastMessage = (index: number) => index === chatStore.messages.length - 1

const scrollToBottom = () => {
  nextTick(() => {
    if (messagesContainer.value) {
      messagesContainer.value.scrollTop = messagesContainer.value.scrollHeight
    }
  })
}

watch(() => chatStore.messages.length, scrollToBottom)
watch(() => chatStore.isLoading, () => {
  if (chatStore.isLoading) {
    scrollToBottom()
  }
})

const handleSendMessage = async () => {
  if (!inputMessage.value.trim() || !chatStore.currentDatabase) {
    return
  }
  if (!chatStore.currentDatasourceId) {
    ElMessage.warning('请先从顶部下拉选择数据源')
    return
  }

  const userMessage = inputMessage.value.trim()
  inputMessage.value = ''

  chatStore.addMessage({
    role: 'user',
    content: userMessage,
  })

  scrollToBottom()

  if (!chatStore.currentThreadId) {
    chatStore.generateNewThreadId()
  }

  chatStore.addMessage({
    role: 'assistant',
    content: '',
  })

  chatStore.setLoading(true)

  try {
    const requestPayload = {
      query: userMessage,
      database_name: chatStore.currentDatabase,
      thread_id: chatStore.currentThreadId,
      ...(chatStore.currentDatasourceId != null ? { datasource_id: chatStore.currentDatasourceId } : {}),
    }
    cancelStream = sendChatMessageStream(
      chatStore.chatMode,
      requestPayload,
      (chunk: string) => {
        const lastMessage = chatStore.messages[chatStore.messages.length - 1]
        if (lastMessage) {
          if (chunk.startsWith('{') && chunk.includes('"error"')) {
          try {
            const parsed = JSON.parse(chunk)
              if (parsed.error) {
                lastMessage.content = `错误: ${parsed.error}`
                scrollToBottom()
                return
              }
            } catch {
            }
          }
          
            lastMessage.content = (lastMessage.content || '') + chunk
          scrollToBottom()
        }
      },
      (error: Error) => {
        console.error('Stream error:', error)
        ElMessage.error(`请求失败: ${error.message}`)
        chatStore.setLoading(false)
        
        const lastMessage = chatStore.messages[chatStore.messages.length - 1]
        if (lastMessage) {
          lastMessage.content = `错误: ${error.message}`
          lastMessage.isCompleted = true
        }
      },
      () => {
        chatStore.setLoading(false)
        cancelStream = null
        
        const lastMessage = chatStore.messages[chatStore.messages.length - 1]
        if (lastMessage && lastMessage.content) {
          lastMessage.isCompleted = true
        }
        
        scrollToBottom()
      }
    )
  } catch (error: any) {
    console.error('Send message error:', error)
    ElMessage.error(`发送失败: ${error.message}`)
    chatStore.setLoading(false)
    
    if (chatStore.messages[chatStore.messages.length - 1]?.content === '') {
      chatStore.messages.pop()
    }
  }
}

const handleNewChat = () => {
  if (cancelStream) {
    cancelStream()
    cancelStream = null
  }
  chatStore.clearMessages()
  chatStore.generateNewThreadId()
  inputMessage.value = ''
  router.replace({ path: '/chat', query: {} })
  ElMessage.success('已开始新对话')
}

const recommendedQuestions = [
  '列出所有姓王的客户信息',
  '找出管理资产最多的前10位客户经理',
  '统计各风险等级的客户数量',
  '查出风险等级为\'进取\'的客户数量',
  '找出所有客户经理中绩效评分最高的前三名的姓名和分数',
  '查询每个产品类型的平均风险评级',
]

const handleQuestionClick = (question: string) => {
  inputMessage.value = question
  handleSendMessage()
}

const formatSql = (sql: string): string => {
  if (!sql) return ''
  
  let formatted = sql
    .replace(/\s+/g, ' ')
    .replace(/\s*,\s*/g, ',\n    ')
    .replace(/\s*SELECT\s+/gi, '\nSELECT ')
    .replace(/\s*FROM\s+/gi, '\nFROM ')
    .replace(/\s*WHERE\s+/gi, '\nWHERE ')
    .replace(/\s*JOIN\s+/gi, '\nJOIN ')
    .replace(/\s*INNER JOIN\s+/gi, '\nINNER JOIN ')
    .replace(/\s*LEFT JOIN\s+/gi, '\nLEFT JOIN ')
    .replace(/\s*RIGHT JOIN\s+/gi, '\nRIGHT JOIN ')
    .replace(/\s*GROUP BY\s+/gi, '\nGROUP BY ')
    .replace(/\s*ORDER BY\s+/gi, '\nORDER BY ')
    .replace(/\s*HAVING\s+/gi, '\nHAVING ')
    .replace(/\s*UNION\s+/gi, '\nUNION ')
    .replace(/\s*AND\s+/gi, '\n    AND ')
    .replace(/\s*OR\s+/gi, '\n    OR ')
    .trim()
  
  return formatted
}

const formatTime = (timestamp: number) => {
  const date = new Date(timestamp)
  const now = new Date()
  const diff = now.getTime() - date.getTime()
  
  if (diff < 60000) {
    return '刚刚'
  } else if (diff < 3600000) {
    return `${Math.floor(diff / 60000)} 分钟前`
  } else if (diff < 86400000) {
    return `${Math.floor(diff / 3600000)} 小时前`
  } else {
    return date.toLocaleString('zh-CN', {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    })
  }
}

/** 根据路由 session_id 加载对话历史，并将会话绑定的数据源设为当前选中的数据库（不清消息、不改 threadId） */
async function loadHistoryForSession(sessionId: string) {
  chatStore.setCurrentThreadId(sessionId)
  try {
    const session = await getChatSession(sessionId).catch(() => null)
    if (session?.datasource_id != null) {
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
      const ds = list.find((d) => d.id === session.datasource_id)
      if (ds) {
        chatStore.setDatasourceOnly(ds.name, session.datasource_id)
      } else {
        chatStore.setDatasourceOnly('', session.datasource_id)
      }
    }
    const res = await listChatMessages(sessionId, 100, 0)
    const items = res.items || []
    chatStore.setMessagesFromHistory(
      items.map((m) => ({
        role: m.role,
        content: m.content || '',
        create_time: m.create_time,
      }))
    )
  } catch (e) {
    console.error('加载对话历史失败:', e)
    chatStore.clearMessages()
  }
}

watch(
  () => route.query.session_id,
  async (sessionId) => {
    if (sessionId && typeof sessionId === 'string') {
      await loadHistoryForSession(sessionId)
    } else {
      chatStore.clearMessages()
      chatStore.generateNewThreadId()
    }
  },
  { immediate: false }
)

onMounted(async () => {
  const sessionId = route.query.session_id
  if (sessionId && typeof sessionId === 'string') {
    await loadHistoryForSession(sessionId)
  } else {
    if (!chatStore.currentThreadId) {
      chatStore.generateNewThreadId()
    }
  }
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
  }
  const q = route.query.q
  if (q && typeof q === 'string' && q.trim()) {
    inputMessage.value = q.trim()
    router.replace({ path: '/chat', query: {} })
    await nextTick()
    handleSendMessage()
  }
})
</script>

<style lang="scss" scoped>
/* ========================================
   对话页面 - ChatGPT 风格白色主题
   ======================================== */
.chat-container {
  height: 100%;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
  background: var(--bg-primary);
}

/* ========================================
   顶部栏
   ======================================== */
.chat-header {
  background: var(--bg-primary);
  border-bottom: 1px solid var(--border-light);
}

.database-dropdown-trigger {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 15px;
  font-weight: 600;
  color: var(--text-title);
  cursor: pointer;
  padding: 8px 12px;
  border-radius: var(--radius-lg);
  transition: all 0.2s;
  
  &:hover {
    background: var(--bg-hover);
    color: var(--brand);
  }
  
  .el-icon {
    font-size: 12px;
    color: var(--text-muted);
  }
}

.chat-header-new-btn {
  font-size: 14px;
  font-weight: 500;
  color: var(--text-secondary);
  background: transparent;
  border: 1px solid var(--border-light);
  padding: 8px 16px;
  border-radius: var(--radius-lg);
  cursor: pointer;
  transition: all 0.2s;
  
  &:hover:not(:disabled) {
    background: var(--bg-hover);
    color: var(--brand);
    border-color: var(--brand);
  }
  
  &:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }
}

/* ========================================
   消息区域
   ======================================== */
.chat-messages {
  &::-webkit-scrollbar {
    width: 6px;
  }
  &::-webkit-scrollbar-track {
    background: transparent;
  }
  &::-webkit-scrollbar-thumb {
    background: var(--border-medium);
    border-radius: var(--radius-full);
    &:hover {
      background: var(--text-muted);
    }
  }
}

/* ========================================
   空状态
   ======================================== */
.empty-title {
  color: var(--text-title);
}

.empty-subtitle {
  color: var(--text-muted);
}

.suggestion-chip {
  padding: 10px 16px;
  border-radius: 9999px;
  background: var(--bg-card, var(--bg-secondary));
  border: 1px solid var(--border-light);
  font-size: 13px;
  color: var(--text-body);
  cursor: pointer;
  transition: border-color 0.2s ease, color 0.2s ease, background 0.2s ease;

  &:hover {
    border-color: var(--brand);
    color: var(--brand);
    background: var(--brand-light);
  }
}

/* ========================================
   消息块
   ======================================== */
.message-block {
  padding: 1rem 0;
  animation: messageIn 0.25s ease-out;
}

.message-block + .message-block {
  padding-top: 0.25rem;
}

.message-row {
  margin: 0 auto;
}

@keyframes messageIn {
  from {
    opacity: 0;
    transform: translateY(8px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

/* 思考块展开动画 */
.think-expand-enter-active,
.think-expand-leave-active {
  transition: opacity 0.2s ease;
}
.think-expand-enter-from,
.think-expand-leave-to {
  opacity: 0;
}

/* ========================================
   头像
   ======================================== */
.avatar-user {
  background: linear-gradient(135deg, var(--accent-purple) 0%, #7c3aed 100%);
  box-shadow: var(--shadow-sm);
}

.avatar-assistant {
  background: linear-gradient(135deg, var(--brand) 0%, var(--accent-cyan) 100%);
  box-shadow: var(--shadow-sm);
}

/* ========================================
   消息气泡
   ======================================== */
.message-bubble {
  word-wrap: break-word;
  word-break: break-word;
}

.bubble-user {
  background: linear-gradient(135deg, var(--brand) 0%, var(--accent-purple) 100%);
  color: #fff;
  padding: 12px 16px;
  border-radius: 16px;
  border-bottom-right-radius: 4px;
  max-width: min(85%, 420px);
  box-shadow: var(--shadow-sm);
}

.bubble-assistant {
  color: var(--text-body);
  padding: 2px 0;
  max-width: 100%;
}

/* ========================================
   思考块
   ======================================== */
.think-block {
  border-radius: var(--radius-lg);
  border: 1px solid var(--border-light);
  overflow: hidden;
  background: var(--bg-secondary);
}

.think-header {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 12px 14px;
  text-align: left;
  font-size: 13px;
  color: var(--text-secondary);
  background: transparent;
  border: none;
  cursor: pointer;
  transition: all 0.2s;
  
  &:hover {
    background: var(--bg-hover);
    color: var(--brand);
  }
}

.think-block .rotate-90 {
  transform: rotate(90deg);
}

.think-body {
  padding: 0 14px 14px;
}

.think-content {
  font-size: 13px;
  line-height: 1.7;
  max-height: 300px;
  overflow-y: auto;
  color: var(--text-muted);
  white-space: pre-wrap;
  word-break: break-word;
}

.message-meta {
  min-height: 20px;
}

/* ========================================
   Markdown 内容
   ======================================== */
.message-text {
  word-wrap: break-word;
  word-break: break-word;
  line-height: 1.75;
  
  &.markdown-content {
    white-space: normal;
    
    :deep(h1), :deep(h2), :deep(h3), :deep(h4), :deep(h5), :deep(h6) {
      font-weight: 600;
      margin-top: 1.25em;
      margin-bottom: 0.5em;
      line-height: 1.3;
      color: var(--text-title);
    }
    
    :deep(h1) {
      font-size: 1.5em;
      border-bottom: 1px solid var(--border-light);
      padding-bottom: 0.4em;
    }
    
    :deep(h2) {
      font-size: 1.3em;
      border-bottom: 1px solid var(--border-light);
      padding-bottom: 0.3em;
    }
    
    :deep(h3) {
      font-size: 1.15em;
    }
    
    :deep(p) {
      margin: 0.75em 0;
    }
    
    :deep(ul), :deep(ol) {
      margin: 0.75em 0;
      padding-left: 1.5em;
    }
    
    :deep(li) {
      margin: 0.35em 0;
    }
    
    :deep(blockquote) {
      border-left: 4px solid var(--brand);
      padding-left: 1em;
      margin: 0.75em 0;
      color: var(--text-secondary);
      font-style: italic;
      background: var(--bg-secondary);
      padding: 12px 16px;
      border-radius: 0 var(--radius-md) var(--radius-md) 0;
    }
    
    :deep(code) {
      background-color: var(--bg-tertiary);
      padding: 0.2em 0.5em;
      border-radius: var(--radius-sm);
      font-family: 'Fira Code', 'Consolas', 'Monaco', 'Courier New', monospace;
      font-size: 0.9em;
      color: var(--accent-purple);
    }
    
    :deep(pre) {
      background-color: #1e293b;
      padding: 16px;
      border-radius: var(--radius-lg);
      overflow-x: auto;
      margin: 0.75em 0;
      
      code {
        background-color: transparent;
        padding: 0;
        color: #e2e8f0;
        font-size: 0.9em;
      }
    }
    
    :deep(table) {
      border-collapse: collapse;
      width: 100%;
      margin: 0.75em 0;
      border-radius: var(--radius-md);
      overflow: hidden;
      
      th, td {
        border: 1px solid var(--border-light);
        padding: 10px 14px;
        text-align: left;
      }
      
      th {
        background-color: var(--bg-secondary);
        font-weight: 600;
        color: var(--text-title);
      }
    }
    
    :deep(a) {
      color: var(--brand);
      text-decoration: none;
      &:hover {
        text-decoration: underline;
      }
    }
    
    :deep(hr) {
      border: none;
      border-top: 1px solid var(--border-light);
      margin: 1.5em 0;
    }
    
    :deep(strong) {
      font-weight: 600;
      color: var(--text-title);
    }
    
    :deep(em) {
      font-style: italic;
    }
  }
}

.message-time {
  color: var(--text-muted);
}

/* ========================================
   加载动画
   ======================================== */
.loading-dot {
  display: inline-block;
  width: 8px;
  height: 8px;
  border-radius: var(--radius-full);
  background: var(--brand);
  animation: loadingBounce 1.2s ease-in-out infinite;
  
  &:nth-child(1) { animation-delay: 0ms; }
  &:nth-child(2) { animation-delay: 150ms; }
  &:nth-child(3) { animation-delay: 300ms; }
}

@keyframes loadingBounce {
  0%, 80%, 100% {
    transform: scale(0.6);
    opacity: 0.4;
  }
  40% {
    transform: scale(1);
    opacity: 1;
  }
}

/* ========================================
   输入区
   ======================================== */
.chat-input {
  background: var(--bg-primary);
  border-top: 1px solid var(--border-light);
}

.input-wrapper {
  border: 1px solid var(--border-light);
  border-radius: 20px;
  background: var(--bg-card, var(--bg-secondary));
  transition: border-color 0.2s ease, box-shadow 0.2s ease;

  &:focus-within {
    border-color: var(--brand);
    box-shadow: 0 0 0 2px var(--brand-light);
  }
}

.chat-textarea {
  :deep(.el-textarea__inner) {
    background: transparent;
    border: none;
    box-shadow: none;
    padding: 12px 14px;
    font-size: 15px;
    line-height: 1.5;
    resize: none;
    min-height: 24px;
    color: var(--text-title);
    
    &:focus {
      box-shadow: none;
      border: none;
    }
    
    &::placeholder {
      color: var(--text-muted);
    }
  }
}

.send-btn {
  width: 44px;
  height: 44px;
  min-width: 44px;
  padding: 0;
  border-radius: var(--radius-lg) !important;
  transition: all 0.2s ease;
  
  &:disabled {
    opacity: 0.4;
  }
}

.warning-text {
  color: var(--accent-orange);
}

.hint-text {
  color: var(--text-muted);
}
</style>
