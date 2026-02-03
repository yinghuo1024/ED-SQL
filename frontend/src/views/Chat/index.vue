<template>
  <div class="chat-container h-full flex flex-col bg-[#f7f7f8]">
    <!-- 顶部栏 - ChatGPT 风格极简 -->
    <div class="chat-header flex-shrink-0 h-14 px-12 flex items-center justify-between bg-[#f7f7f8]">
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
        class="chat-header-new-btn text-sm text-gray-600 px-4 py-2 rounded-md transition-colors"
        @click="handleNewChat"
        :disabled="chatStore.isLoading"
      >
        新对话
      </button>
    </div>

    <!-- 消息区域 - 全宽块状布局 -->
    <div class="chat-messages flex-1 overflow-y-auto" ref="messagesContainer">
      <div class="messages-inner max-w-3xl mx-auto px-4 py-6">
        <!-- 空状态 - ChatGPT 风格：大标题 + 建议问题 -->
        <div
          v-if="chatStore.messages.length === 0 && chatStore.currentDatabase === 'financial_asset_management'"
          class="empty-chatgpt flex flex-col items-center pt-16 pb-8"
        >
          <h1 class="text-3xl font-semibold text-gray-800 mb-2">今天我能帮您做什么？</h1>
          <p class="text-gray-500 mb-8">选择一个问题开始，或在下方输入您的问题</p>
          <div class="suggestions flex flex-wrap justify-center gap-2 max-w-2xl">
            <button
              v-for="(question, index) in recommendedQuestions"
              :key="index"
              class="suggestion-chip px-4 py-2.5 rounded-full bg-white border border-gray-200 text-sm text-gray-700 hover:bg-gray-50 hover:border-gray-300 transition-colors shadow-sm"
              @click="handleQuestionClick(question)"
            >
              {{ question }}
            </button>
          </div>
        </div>

        <div
          v-else-if="chatStore.messages.length === 0"
          class="empty-state flex flex-col items-center justify-center py-24 text-gray-500"
        >
          <h2 class="text-xl font-medium text-gray-700 mb-2">开始您的数据分析</h2>
          <p class="text-sm">请先选择数据库，然后输入您的问题</p>
        </div>

        <!-- 消息列表 - 全宽块，左头像右内容 / 右气泡 -->
        <template v-else>
          <div
            v-for="message in chatStore.messages"
            :key="message.id"
            class="message-block py-6"
            :class="message.role === 'user' ? 'bg-[#f7f7f8] -mx-4 px-4 rounded-lg' : ''"
          >
            <div class="flex gap-4 max-w-3xl" :class="{ 'flex-row-reverse': message.role === 'user' }">
              <!-- 头像 -->
              <div
                class="avatar flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center"
                :class="message.role === 'user' ? 'bg-[#5436DA]' : 'bg-[#1677ff]'"
              >
                <el-icon :size="16" class="text-white">
                  <UserFilled v-if="message.role === 'user'" />
                  <Service v-else />
                </el-icon>
              </div>
              <!-- 内容 -->
              <div class="message-body flex-1 min-w-0" :class="{ 'flex justify-end': message.role === 'user' }">
                <div
                  class="message-bubble text-[15px] leading-relaxed"
                  :class="message.role === 'user' ? 'bg-[#5436DA] text-white px-4 py-3 rounded-2xl rounded-br-md max-w-[85%]' : 'text-gray-800'"
                >
                  <!-- SQL 代码块 -->
                  <div v-if="getExtractedSql(message)" class="mb-4">
                    <div class="flex items-center justify-between mb-2">
                      <span class="text-sm font-medium text-gray-600">生成的 SQL</span>
                      <button
                        class="text-xs text-[#1677ff] hover:underline"
                        @click="copyToClipboard(getExtractedSql(message)!)"
                      >
                        复制
                      </button>
                    </div>
                    <div class="sql-container bg-[#1e1e1e] rounded-lg p-4 overflow-x-auto">
                      <pre class="sql-code text-[#4ade80] text-sm whitespace-pre"><code>{{ formatSql(getExtractedSql(message)!) }}</code></pre>
                    </div>
                  </div>
                  <div
                    v-if="getDisplayContent(message)"
                    class="message-text markdown-content"
                    v-html="renderMarkdown(getDisplayContent(message))"
                  ></div>
                </div>
                <div class="flex items-center gap-2 mt-1.5" :class="{ 'justify-end': message.role === 'user' }">
                  <span class="text-xs text-gray-400">{{ formatTime(message.timestamp) }}</span>
                  <el-button
                    v-if="message.role === 'assistant' && message.enforce_report && message.isCompleted && message.content"
                    :icon="Download"
                    size="small"
                    text
                    class="text-xs text-gray-500 hover:text-[#1677ff]"
                    @click="downloadReport(message)"
                  >
                    下载报告
                  </el-button>
                </div>
              </div>
            </div>
          </div>

          <!-- 加载中 -->
          <div v-if="chatStore.isLoading" class="loading-row flex items-center gap-3 py-4 text-gray-500">
            <div class="w-8 h-8 rounded-full bg-[#1677ff] flex items-center justify-center flex-shrink-0">
              <el-icon :size="16" class="text-white"><Service /></el-icon>
            </div>
            <div class="flex items-center gap-2">
              <span class="inline-block w-2 h-2 rounded-full bg-gray-400 animate-bounce" style="animation-delay: 0ms"></span>
              <span class="inline-block w-2 h-2 rounded-full bg-gray-400 animate-bounce" style="animation-delay: 150ms"></span>
              <span class="inline-block w-2 h-2 rounded-full bg-gray-400 animate-bounce" style="animation-delay: 300ms"></span>
            </div>
          </div>
        </template>
      </div>
    </div>

    <!-- 输入区 - ChatGPT 风格圆角框 -->
    <div class="chat-input flex-shrink-0 px-4 py-4 bg-[#f7f7f8]">
      <div class="max-w-3xl mx-auto">
        <div
          class="input-wrapper rounded-2xl bg-white border border-gray-200 shadow-[0_0_0_1px_rgba(0,0,0,.06),0_2px_4px_rgba(0,0,0,.04)] hover:shadow-[0_0_0_1px_rgba(0,0,0,.08),0_4px_12px_rgba(0,0,0,.08)] transition-shadow"
          :class="{ 'ring-1 ring-[#1677ff]/30': inputMessage.trim() }"
        >
          <div class="flex items-end gap-2 p-2">
            <div class="flex-1 min-w-0">
              <el-input
                v-model="inputMessage"
                type="textarea"
                :rows="1"
                :autosize="{ minRows: 1, maxRows: 8 }"
                placeholder="发送消息..."
                :disabled="!chatStore.currentDatabase || chatStore.isLoading"
                @keydown.enter.exact.prevent="handleSendMessage"
                @keydown.enter.shift.exact="() => {}"
                class="chatgpt-textarea"
                resize="none"
              />
              <p v-if="!chatStore.currentDatabase" class="text-xs text-amber-600 px-3 pb-1 flex items-center gap-1">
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
              class="send-btn-chatgpt !bg-[#1677ff] hover:!bg-[#4096ff] border-0"
              :loading="chatStore.isLoading"
              circle
            />
          </div>
        </div>
        <div class="mt-2 flex items-center justify-end flex-wrap gap-2 px-1">
          <span class="text-xs text-gray-400">Shift + Enter 换行</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, nextTick, onMounted, watch, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useChatStore } from '@/stores/chat'
import { sendChatMessageStream } from '@/api/chat'
import { getDataSources } from '@/api/datasource'
import { marked } from 'marked'
import {
  Refresh,
  ChatDotRound,
  UserFilled,
  Service,
  DocumentCopy,
  Loading,
  Promotion,
  Warning,
  ArrowRight,
  ArrowDown,
  QuestionFilled,
  Download,
} from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'

// 提取 SQL 的工具函数
function extractSqlFromContent(content: string, sqlFromMessage?: string): { sql: string | null; text: string } {
  if (!content) return { sql: sqlFromMessage || null, text: content }
  
  // 优先使用消息中的 sql 字段
  if (sqlFromMessage) {
    // 从内容中移除 SQL 代码块
    const sqlBlockPattern = /```(?:sql)?\s*\n?.*?```/gis
    const text = content.replace(sqlBlockPattern, '').trim()
    return { sql: sqlFromMessage, text }
  }
  
  // 匹配 markdown 代码块中的 SQL
  // 先尝试匹配完整的代码块（已闭合的）
  const sqlBlockPattern = /```(?:sql)?\s*\n?([\s\S]*?)```/gi
  const matches = Array.from(content.matchAll(sqlBlockPattern))
  
  if (matches.length > 0) {
    // 取最后一个匹配（可能是最完整的）
    let sql = matches[matches.length - 1][1].trim()
    
    // 移除 SQL 代码块后的文本
    const text = content.replace(sqlBlockPattern, '').trim()
    return { sql: sql || null, text }
  }
  
  // 如果没有完整的代码块，检查是否有未闭合的SQL代码块（流式输出中可能发生）
  const openCodeBlockPattern = /```(?:sql)?\s*\n?([\s\S]*)$/i
  const openMatch = content.match(openCodeBlockPattern)
  if (openMatch) {
    // 有未闭合的代码块，提取其中的SQL
    let sql = openMatch[1].trim()
    
    // 如果SQL看起来完整（以分号结尾），使用它
    if (sql.endsWith(';')) {
      const text = content.replace(openCodeBlockPattern, '').trim()
      return { sql, text }
    }
    // 否则，尝试查找SQL的结束位置
    const semicolonPos = sql.lastIndexOf(';')
    if (semicolonPos > 0) {
      sql = sql.substring(0, semicolonPos + 1).trim()
      const text = content.replace(openCodeBlockPattern, '').trim()
      return { sql, text }
    }
  }
  
  // 如果没有代码块，尝试查找 SQL 关键字
  const sqlKeywords = /(SELECT|INSERT|UPDATE|DELETE|CREATE|DROP|ALTER|WITH)\s+/i
  const match = content.match(sqlKeywords)
  
  if (match) {
    const startPos = match.index || 0
    let sql = content.substring(startPos)
    // 找到 SQL 结束位置（分号或文本末尾）
    const semicolonPos = sql.indexOf(';')
    if (semicolonPos > 0) {
      sql = sql.substring(0, semicolonPos + 1)
    } else {
      // 如果没有分号，尝试找到下一个SQL关键字或文本末尾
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

// 获取提取的 SQL
const getExtractedSql = (message: any): string | null => {
  // 优先使用消息的 sql 字段
  if (message.sql) {
    return message.sql
  }
  return extractSqlFromContent(message.content).sql
}

// 获取显示的内容（移除 SQL 后的文本）
const getDisplayContent = (message: any): string => {
  // 如果消息有 sql 字段，从内容中移除 SQL 代码块
  if (message.sql) {
    const sqlBlockPattern = /```(?:sql)?\s*\n?.*?```/gis
    return message.content.replace(sqlBlockPattern, '').trim()
  }
  const extracted = extractSqlFromContent(message.content)
  return extracted.text || (extracted.sql ? '' : message.content)
}

// 渲染 Markdown 为 HTML
const renderMarkdown = (content: string): string => {
  if (!content) return ''
  
  try {
    // 配置 marked 选项
    marked.setOptions({
      breaks: true, // 支持换行
      gfm: true, // 支持 GitHub Flavored Markdown
    })
    
    return marked.parse(content)
  } catch (error) {
    console.error('Markdown rendering error:', error)
    // 如果渲染失败，返回转义后的原始内容
    return content.replace(/</g, '&lt;').replace(/>/g, '&gt;')
  }
}

const route = useRoute()
const router = useRouter()
const chatStore = useChatStore()
const inputMessage = ref('')
const messagesContainer = ref<HTMLElement>()
let cancelStream: (() => void) | null = null

// 当前数据库显示名称
const currentDatabaseLabel = computed(() => {
  if (!chatStore.currentDatabase) return '默认数据库'
  const db = chatStore.availableDatabases.find((d: any) => d.name === chatStore.currentDatabase)
  return db?.label || chatStore.currentDatabase || '默认数据库'
})

// 处理数据库切换
const handleDatabaseChange = (value: string) => {
  chatStore.setDatabase(value)
}

// 下拉菜单选择数据库（传入整条项以携带 id，供 nl2sql 使用）
const handleDatabaseSelect = (db: { name: string; label: string; id?: number }) => {
  chatStore.setDatabase(db.name, db.id)
}

// 自动滚动到底部
const scrollToBottom = () => {
  nextTick(() => {
    if (messagesContainer.value) {
      messagesContainer.value.scrollTop = messagesContainer.value.scrollHeight
    }
  })
}

// 监听消息变化，自动滚动
watch(() => chatStore.messages.length, scrollToBottom)
watch(() => chatStore.isLoading, () => {
  if (chatStore.isLoading) {
    scrollToBottom()
  }
})

// 发送消息
const handleSendMessage = async () => {
  if (!inputMessage.value.trim() || !chatStore.currentDatabase) {
    return
  }
  if (chatStore.chatMode === 'nl2sql' && !chatStore.currentDatasourceId) {
    ElMessage.warning('请先从顶部下拉选择数据源（nl2sql 模式需要数据源 ID）')
    return
  }

  const userMessage = inputMessage.value.trim()
  inputMessage.value = ''

  // 添加用户消息
  chatStore.addMessage({
    role: 'user',
    content: userMessage,
  })

  scrollToBottom()

  // 确保有线程ID
  if (!chatStore.currentThreadId) {
    chatStore.generateNewThreadId()
  }

  // 计算是否启用报告模式（仅在 agent 模式下且子模式为 report 时启用）
  const enforceReport = chatStore.chatMode === 'agent' && chatStore.agentSubMode === 'report'
  
  // 添加助手消息占位符，保存 enforce_report 标记
  chatStore.addMessage({
    role: 'assistant',
    content: '',
    enforce_report: enforceReport,
  })

  chatStore.setLoading(true)

  try {
    // 使用流式响应，根据模式选择不同的接口
    const requestPayload = {
      query: userMessage,
      database_name: chatStore.currentDatabase,
      thread_id: chatStore.currentThreadId,
      enforce_report: enforceReport,
      ...(chatStore.chatMode === 'nl2sql' ? { datasource_id: chatStore.currentDatasourceId } : {}),
    }
    cancelStream = sendChatMessageStream(
      chatStore.chatMode,
      requestPayload,
      (chunk: string) => {
        // 更新最后一条消息
        const lastMessage = chatStore.messages[chatStore.messages.length - 1]
        if (lastMessage) {
          // 新后端流式输出只传递纯文本内容块，直接追加
          // 如果收到错误信息（JSON 格式），特殊处理
          if (chunk.startsWith('{') && chunk.includes('"error"')) {
          try {
            const parsed = JSON.parse(chunk)
              if (parsed.error) {
                lastMessage.content = `❌ 错误: ${parsed.error}`
                scrollToBottom()
                return
              }
            } catch {
              // 解析失败，当作普通内容处理
            }
          }
          
          // 直接追加内容块（流式输出）
            lastMessage.content = (lastMessage.content || '') + chunk
          
          // 每次更新内容后，都重新从完整内容中提取SQL（确保获取完整的SQL）
          const extracted = extractSqlFromContent(lastMessage.content)
          if (extracted.sql) {
            // 如果提取到SQL，更新（可能会覆盖之前的部分SQL）
            lastMessage.sql = extracted.sql
          }
          
          scrollToBottom()
        }
      },
      (error: Error) => {
        console.error('Stream error:', error)
        ElMessage.error(`请求失败: ${error.message}`)
        chatStore.setLoading(false)
        
        // 更新最后一条消息显示错误
        const lastMessage = chatStore.messages[chatStore.messages.length - 1]
        if (lastMessage) {
          lastMessage.content = `❌ 错误: ${error.message}`
          // 即使出错也标记为已完成，避免一直显示加载状态
          lastMessage.isCompleted = true
        }
      },
      () => {
        chatStore.setLoading(false)
        cancelStream = null
        
        // 流式输出完成后，确保从完整内容中提取SQL，并标记消息为已完成
        const lastMessage = chatStore.messages[chatStore.messages.length - 1]
        if (lastMessage && lastMessage.content) {
          const extracted = extractSqlFromContent(lastMessage.content)
          if (extracted.sql) {
            // 确保SQL是完整的
            lastMessage.sql = extracted.sql
          }
          // 标记消息为已完成
          lastMessage.isCompleted = true
        }
        
        scrollToBottom()
      }
    )
  } catch (error: any) {
    console.error('Send message error:', error)
    ElMessage.error(`发送失败: ${error.message}`)
    chatStore.setLoading(false)
    
    // 移除空的助手消息
    if (chatStore.messages[chatStore.messages.length - 1]?.content === '') {
      chatStore.messages.pop()
    }
  }
}

// 新建对话
const handleNewChat = () => {
  if (cancelStream) {
    cancelStream()
    cancelStream = null
  }
  chatStore.clearMessages()
  chatStore.generateNewThreadId()
  inputMessage.value = ''
  ElMessage.success('已开始新对话')
}

// 复制到剪贴板
const copyToClipboard = async (text: string) => {
  try {
    await navigator.clipboard.writeText(text)
    ElMessage.success('已复制到剪贴板')
  } catch (error) {
    ElMessage.error('复制失败')
  }
}

// 移除内容开头的 SQL 代码块（用于下载）
const removeLeadingSqlBlock = (content: string): string => {
  if (!content) return content
  
  // 匹配开头的 SQL 代码块（```sql 或 ``` 开头）
  const leadingSqlPattern = /^```(?:sql)?\s*\n?[\s\S]*?```\s*\n?/i
  return content.replace(leadingSqlPattern, '').trim()
}

// 从内容中提取第一行的标题（# 后面的内容）
const extractTitleFromContent = (content: string): string | null => {
  if (!content) return null
  
  // 移除开头的 SQL 代码块
  const cleanContent = removeLeadingSqlBlock(content)
  
  // 查找第一行以 # 开头（h1 标题）的行
  const lines = cleanContent.split('\n')
  for (const line of lines) {
    const trimmed = line.trim()
    // 匹配 # 后面跟着空格，然后是标题内容
    const h1Match = trimmed.match(/^#\s+(.+)$/)
    if (h1Match) {
      return h1Match[1].trim()
    }
  }
  
  return null
}

// 清理文件名（移除不适合作为文件名的字符）
const sanitizeFileName = (filename: string): string => {
  // 移除或替换不适合作为文件名的字符
  return filename
    .replace(/[<>:"/\\|?*]/g, '') // 移除 Windows 不允许的字符
    .replace(/\s+/g, '_') // 将空格替换为下划线
    .replace(/_{2,}/g, '_') // 将多个下划线替换为单个
    .trim()
    .slice(0, 100) // 限制长度
}

// 下载报告为 Markdown 文件
const downloadReport = (message: any) => {
  if (!message.content) {
    ElMessage.warning('报告内容为空，无法下载')
    return
  }

  // 检查消息是否已完成
  if (!message.isCompleted) {
    ElMessage.warning('报告尚未生成完成，请稍候')
    return
  }

  try {
    // 从内容中提取标题作为文件名（在移除 SQL 代码块之前提取，以便正确找到标题）
    let filename = '数据分析报告.md' // 默认文件名
    const title = extractTitleFromContent(message.content)
    if (title && title.trim()) {
      const sanitizedTitle = sanitizeFileName(title)
      if (sanitizedTitle) {
        filename = `${sanitizedTitle}.md`
      }
    }
    
    // 如果提取的标题为空或无效，使用时间戳作为后备
    if (filename === '数据分析报告.md') {
      const date = new Date(message.timestamp)
      const year = date.getFullYear()
      const month = String(date.getMonth() + 1).padStart(2, '0')
      const day = String(date.getDate()).padStart(2, '0')
      const hours = String(date.getHours()).padStart(2, '0')
      const minutes = String(date.getMinutes()).padStart(2, '0')
      const seconds = String(date.getSeconds()).padStart(2, '0')
      filename = `数据分析报告_${year}${month}${day}_${hours}${minutes}${seconds}.md`
    }
    
    // 移除开头的 SQL 代码块（用于下载内容）
    const content = removeLeadingSqlBlock(message.content)

    // 创建 Blob 对象
    const blob = new Blob([content], { type: 'text/markdown;charset=utf-8' })
    
    // 创建下载链接
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = filename
    link.style.display = 'none'
    
    // 触发下载
    document.body.appendChild(link)
    link.click()
    
    // 清理
    document.body.removeChild(link)
    URL.revokeObjectURL(url)
    
    ElMessage.success('报告下载成功')
  } catch (error: any) {
    console.error('Download error:', error)
    ElMessage.error(`下载失败: ${error.message}`)
  }
}

// 推荐问题列表（针对 financial_asset_management 数据库）
const recommendedQuestions = [
  '列出所有姓王的客户信息',
  '找出管理资产最多的前10位客户经理',
  '统计各风险等级的客户数量',
  '查出风险等级为\'进取\'的客户数量',
  '找出所有客户经理中绩效评分最高的前三名的姓名和分数',
  '查询每个产品类型的平均风险评级',
]

// 点击推荐问题
const handleQuestionClick = (question: string) => {
  inputMessage.value = question
  handleSendMessage()
}

// 格式化 SQL（美化显示）
const formatSql = (sql: string): string => {
  if (!sql) return ''
  
  // 基本的 SQL 格式化
  let formatted = sql
    .replace(/\s+/g, ' ') // 多个空格替换为单个
    .replace(/\s*,\s*/g, ',\n    ') // 逗号后换行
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

// 格式化时间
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

onMounted(async () => {
  if (!chatStore.currentThreadId) {
    chatStore.generateNewThreadId()
  }
  // 加载数据源列表，供 nl2sql 模式使用（下拉选项与 datasource_id）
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
    // 接口失败时保留默认列表（无 id，nl2sql 需用户从下拉选择数据源）
  }
  // 从首页「运行分析」带过来的问题：自动填入并发送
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
.chat-container {
  height: 100%;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
}

.chat-messages {
  &::-webkit-scrollbar {
    width: 8px;
  }
  &::-webkit-scrollbar-track {
    background: transparent;
  }
  &::-webkit-scrollbar-thumb {
    background: #d1d5db;
    border-radius: 4px;
    &:hover {
      background: #9ca3af;
    }
  }
}

.empty-chatgpt h1 {
  letter-spacing: -0.02em;
}

.suggestion-chip {
  transition: all 0.15s ease;
}

.message-block {
  animation: messageIn 0.25s ease-out;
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

.message-bubble {
  word-wrap: break-word;
  word-break: break-word;
}

.message-text {
  word-wrap: break-word;
  word-break: break-word;
  line-height: 1.8;
  
  &.markdown-content {
    white-space: normal;
    
    // Markdown 样式
    :deep(h1), :deep(h2), :deep(h3), :deep(h4), :deep(h5), :deep(h6) {
      font-weight: 600;
      margin-top: 1em;
      margin-bottom: 0.5em;
      line-height: 1.25;
    }
    
    :deep(h1) {
      font-size: 1.5em;
      border-bottom: 1px solid #e5e7eb;
      padding-bottom: 0.3em;
    }
    
    :deep(h2) {
      font-size: 1.3em;
      border-bottom: 1px solid #e5e7eb;
      padding-bottom: 0.3em;
    }
    
    :deep(h3) {
      font-size: 1.1em;
    }
    
    :deep(p) {
      margin: 0.5em 0;
    }
    
    :deep(ul), :deep(ol) {
      margin: 0.5em 0;
      padding-left: 1.5em;
    }
    
    :deep(li) {
      margin: 0.25em 0;
    }
    
    :deep(blockquote) {
      border-left: 4px solid #1677ff;
      padding-left: 1em;
      margin: 0.5em 0;
      color: #6b7280;
      font-style: italic;
    }
    
    :deep(code) {
      background-color: #f3f4f6;
      padding: 0.2em 0.4em;
      border-radius: 3px;
      font-family: 'Fira Code', 'Consolas', 'Monaco', 'Courier New', monospace;
      font-size: 0.9em;
      color: #e11d48;
    }
    
    :deep(pre) {
      background-color: #1f2937;
      padding: 1em;
      border-radius: 6px;
      overflow-x: auto;
      margin: 0.5em 0;
      
      code {
        background-color: transparent;
        padding: 0;
        color: #e5e7eb;
        font-size: 0.9em;
      }
    }
    
    :deep(table) {
      border-collapse: collapse;
      width: 100%;
      margin: 0.5em 0;
      
      th, td {
        border: 1px solid #e5e7eb;
        padding: 0.5em;
        text-align: left;
      }
      
      th {
        background-color: #f9fafb;
        font-weight: 600;
      }
    }
    
    :deep(a) {
      color: #1677ff;
      text-decoration: none;
      &:hover {
        text-decoration: underline;
      }
    }
    
    :deep(hr) {
      border: none;
      border-top: 1px solid #e5e7eb;
      margin: 1em 0;
    }
    
    :deep(strong) {
      font-weight: 600;
    }
    
    :deep(em) {
      font-style: italic;
    }
  }
}

.sql-container {
  position: relative;
  
  &::before {
    content: '';
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    height: 1px;
    background: linear-gradient(90deg, transparent, rgba(34, 197, 94, 0.3), transparent);
  }
}

.sql-code {
  font-family: 'Fira Code', 'Consolas', 'Monaco', 'Courier New', monospace;
  line-height: 1.8;
  font-size: 13px;
  color: #4ade80;
  text-shadow: 0 0 10px rgba(74, 222, 128, 0.3);
  
  code {
    display: block;
    white-space: pre;
    word-break: normal;
    overflow-wrap: normal;
  }
  
  // SQL 关键字高亮（可选）
  :deep(code) {
    .sql-keyword {
      color: #60a5fa;
      font-weight: 600;
    }
  }
}

.loading-indicator {
  animation: pulse 1.5s ease-in-out infinite;
}

@keyframes pulse {
  0%, 100% {
    opacity: 1;
  }
  50% {
    opacity: 0.5;
  }
}

.recommended-questions {
  animation: fadeInUp 0.5s ease-out;
}

.question-card {
  transition: all 0.2s ease;
  
  &:hover {
    transform: translateX(4px);
  }
}

.question-number {
  margin-top: 2px;
}

.chatgpt-textarea {
  :deep(.el-textarea__inner) {
    background: transparent;
    border: none;
    box-shadow: none;
    padding: 12px 14px;
    font-size: 15px;
    line-height: 1.5;
    resize: none;
    min-height: 24px;
    &:focus {
      box-shadow: none;
      border: none;
    }
    &::placeholder {
      color: #9ca3af;
    }
  }
}

.send-btn-chatgpt {
  width: 36px;
  height: 36px;
  min-width: 36px;
  padding: 0;
  transition: opacity 0.2s;
  &:disabled {
    opacity: 0.4;
  }
}

.database-select-chatgpt,
.chatgpt-select {
  :deep(.el-input__wrapper) {
    background: #f7f7f8;
    border-radius: 8px;
    box-shadow: none;
    border: 1px solid transparent;
    &:hover {
      background: #ececec;
    }
  }
}

/* 数据库下拉选择器 */
.database-dropdown-trigger {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 15px;
  font-weight: 500;
  color: #333;
  cursor: pointer;
  padding: 8px 0;
  user-select: none;
  transition: color 0.2s;
  
  &:hover {
    color: #1677ff;
  }
  
  .el-icon {
    font-size: 12px;
    color: #999;
    transition: color 0.2s, transform 0.2s;
  }
  
  &:hover .el-icon {
    color: #1677ff;
  }
}

/* 顶端右侧「新对话」：悬停绿色 */
.chat-header-new-btn:hover:not(:disabled) {
  background: rgba(22, 119, 255, 0.1);
  color: #1677ff;
}

</style>
