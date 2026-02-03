/**
 * 对话状态管理
 */
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  sql?: string
  timestamp: number
  enforce_report?: boolean  // 是否为报告模式
  isCompleted?: boolean  // 消息是否已完成生成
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

  // 当前选择的模式：agent 或 nl2sql
  const chatMode = ref<ChatMode>('agent')

  // agent 模式下的子模式：普通模式或报告模式
  const agentSubMode = ref<AgentSubMode>('normal')

  // 可用数据库/数据源列表（id 用于 nl2sql 接口）
  const availableDatabases = ref<Array<{ name: string; label: string; id?: number }>>([
    { name: 'financial_asset_management', label: '金融资产管理' },
    { name: 'Healthcare_Analytics_Competition', label: '医疗健康分析竞赛' },
  ])
  
  // 当前数据库的显示名称
  const currentDatabaseLabel = computed(() => {
    const db = availableDatabases.value.find(d => d.name === currentDatabase.value)
    return db?.label || currentDatabase.value
  })
  
  /**
   * 设置当前数据库（可选 datasourceId，nl2sql 模式必填）
   */
  function setDatabase(databaseName: string, datasourceId?: number) {
    currentDatabase.value = databaseName
    if (datasourceId != null) currentDatasourceId.value = datasourceId
    clearMessages()
    generateNewThreadId()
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
   * 更新最后一条消息（用于流式响应）
   */
  function updateLastMessage(content: string, sql?: string) {
    const lastMessage = messages.value[messages.value.length - 1]
    if (lastMessage && lastMessage.role === 'assistant') {
      lastMessage.content = content
      if (sql) {
        lastMessage.sql = sql
      }
    }
  }
  
  /**
   * 清空消息
   */
  function clearMessages() {
    messages.value = []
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
    setDatabase,
    setAvailableDatabases,
    generateNewThreadId,
    addMessage,
    updateLastMessage,
    clearMessages,
    setLoading,
    setChatMode,
    setAgentSubMode,
  }
})

