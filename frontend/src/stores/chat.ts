/**
 * 对话状态管理
 */
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import type { ReasoningStepEvent } from '@/api/chat'
import { listChatSessions } from '@/api/chat'

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  sql?: string
  timestamp: number
  isCompleted?: boolean
  reasoningSteps?: ReasoningStepEvent[]
}

// 模式类型定义
export type ChatMode = 'agent' | 'nl2sql'
export type AgentSubMode = 'normal' | 'report'

export const useChatStore = defineStore('chat', () => {
  // 当前选择的数据库（名称，用于展示）
  const currentDatabase = ref<string>('')
  // 当前数据源 ID（nl2sql 接口必填）
  const currentDatasourceId = ref<number>(0)

  // 当前对话线程ID
  const currentThreadId = ref<string>('')

  // 对话消息列表
  const messages = ref<ChatMessage[]>([])

  // 是否正在加载
  const isLoading = ref(false)

  // 当前选择的模式：agent 或 nl2sql（默认 nl2sql，后端仅实现 nl2sql 流式接口）
  const chatMode = ref<ChatMode>('nl2sql')

  // agent 模式下的子模式：普通模式或报告模式
  const agentSubMode = ref<AgentSubMode>('normal')

  // 可用数据库/数据源列表（id 用于 nl2sql 接口）
  const availableDatabases = ref<Array<{ name: string; label: string; id?: number }>>([
    { name: 'financial_asset_management', label: '金融资产管理' },
    { name: 'Healthcare_Analytics_Competition', label: '医疗健康分析竞赛' },
  ])

  // 对话历史列表
  const conversationList = ref<Array<{ id: string; title: string }>>([])
  const conversationListLoading = ref(false)
  
  // 当前数据库的显示名称
  const currentDatabaseLabel = computed(() => {
    const db = availableDatabases.value.find(d => d.name === currentDatabase.value)
    return db?.label || currentDatabase.value
  })
  
  /**
   * 设置当前数据库（可选 datasourceId，nl2sql 模式必填）。会清空消息并生成新 threadId，仅用于「新对话」或切换库。
   */
  function setDatabase(databaseName: string, datasourceId?: number) {
    currentDatabase.value = databaseName
    if (datasourceId != null) currentDatasourceId.value = datasourceId
    clearMessages()
    generateNewThreadId()
  }

  /**
   * 仅设置当前数据源（不改 threadId、不清空消息）。用于加载已有会话时恢复选中的数据库。
   */
  function setDatasourceOnly(databaseName: string, datasourceId?: number) {
    currentDatabase.value = databaseName
    if (datasourceId != null) currentDatasourceId.value = datasourceId
  }

  /**
   * 设置可用数据源列表（从 API 加载后调用，用于下拉与 nl2sql 的 datasource_id）
   */
  function setAvailableDatabases(list: Array<{ name: string; label: string; id: number }>) {
    availableDatabases.value = list
  }
  
  /**
   * 生成新的线程ID
   */
  function generateNewThreadId() {
    currentThreadId.value = `thread_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`
  }

  /**
   * 设置当前线程/会话 ID（用于加载已有会话时与后端 session_id 一致）
   */
  function setCurrentThreadId(threadId: string) {
    currentThreadId.value = threadId
  }
  
  /**
   * 添加消息
   */
  function addMessage(message: Omit<ChatMessage, 'id' | 'timestamp'>) {
    messages.value.push({
      ...message,
      id: `msg_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`,
      timestamp: Date.now(),
    })
  }
  
  /**
   * 更新最后一条消息（用于流式响应）；SQL 仅从 content 展示时解析，不在此处写入
   */
  function updateLastMessage(content: string) {
    const lastMessage = messages.value[messages.value.length - 1]
    if (lastMessage && lastMessage.role === 'assistant') {
      lastMessage.content = content
    }
  }
  
  /**
   * 清空消息
   */
  function clearMessages() {
    messages.value = []
  }

  /**
   * 从接口返回的历史消息设置到当前对话（用于加载某会话的历史）
   * items 按时间正序，角色为 user | assistant，create_time 转为 timestamp
   */
  function setMessagesFromHistory(
    items: Array<{ role: string; content: string; create_time?: string; message_metadata?: Record<string, unknown> }>
  ) {
    messages.value = items.map((item, index) => ({
      id: `msg_hist_${index}_${Date.now()}`,
      role: (item.role === 'user' || item.role === 'assistant' ? item.role : 'user') as 'user' | 'assistant',
      content: item.content || '',
      timestamp: item.create_time ? new Date(item.create_time).getTime() : Date.now(),
      isCompleted: true,
      reasoningSteps: (item.message_metadata?.reasoning_steps as ReasoningStepEvent[]) || [],
    }))
  }
  
  /**
   * 设置加载状态
   */
  function setLoading(loading: boolean) {
    isLoading.value = loading
  }
  
  /**
   * 设置对话模式
   */
  function setChatMode(mode: ChatMode) {
    chatMode.value = mode
    // 切换模式时，清空当前对话
    clearMessages()
    generateNewThreadId()
  }
  
  /**
   * 设置 agent 子模式
   */
  function setAgentSubMode(subMode: AgentSubMode) {
    agentSubMode.value = subMode
  }

  /**
   * 获取对话历史列表
   */
  async function fetchConversationList() {
    conversationListLoading.value = true
    try {
      const res = await listChatSessions(100, 0)
      conversationList.value = (res.items || []).map((s) => ({
        id: s.id,
        title: s.title || '新对话'
      }))
    } catch {
      conversationList.value = []
    } finally {
      conversationListLoading.value = false
    }
  }

  /**
   * 刷新对话历史列表（延迟执行，确保后端已创建会话）
   */
  function refreshConversationList() {
    setTimeout(() => {
      fetchConversationList()
    }, 500)
  }

  return {
    currentDatabase,
    currentDatasourceId,
    currentDatabaseLabel,
    currentThreadId,
    messages,
    isLoading,
    availableDatabases,
    chatMode,
    agentSubMode,
    conversationList,
    conversationListLoading,
    setDatabase,
    setDatasourceOnly,
    setAvailableDatabases,
    generateNewThreadId,
    setCurrentThreadId,
    addMessage,
    updateLastMessage,
    clearMessages,
    setMessagesFromHistory,
    setLoading,
    setChatMode,
    setAgentSubMode,
    fetchConversationList,
    refreshConversationList,
  }
})

