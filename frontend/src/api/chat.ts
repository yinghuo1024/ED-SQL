/**
 * 对话相关 API
 */
import { request } from '@/utils/request'

export interface ChatRequest {
  query: string
  database_name: string
  thread_id: string
  enforce_report?: boolean
  /** nl2sql 流式/非流式接口必填：数据源 ID */
  datasource_id?: number
}

export interface ChatResponse {
  success: boolean
  sql?: string
  answer?: string
  error?: string
}

const API_BASE_URL = '/api'

/**
 * 发送 nl2sql 对话请求（非流式）
 */
export async function sendNl2SqlChatMessage(request: ChatRequest): Promise<ChatResponse> {
  const body: Record<string, unknown> = {
    query: request.query,
    thread_id: request.thread_id,
    datasource_id: request.datasource_id,
  }
  if (request.datasource_id == null) {
    throw new Error('nl2sql 接口需要提供 datasource_id')
  }
  const response = await request(`${API_BASE_URL}/nl2sql/chat`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(body),
  })

  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: '请求失败' }))
    throw new Error(error.detail || `HTTP error! status: ${response.status}`)
  }

  return await response.json()
}

/**
 * 发送 data_agent 对话请求（流式响应）
 */
export function sendDataAgentChatMessageStream(
  request: ChatRequest,
  onMessage: (chunk: string) => void,
  onError?: (error: Error) => void,
  onComplete?: () => void
): () => void {
  const abortController = new AbortController()

  request(`${API_BASE_URL}/data_agent/chat/stream`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(request),
    signal: abortController.signal,
  })
    .then(async (response) => {
      if (!response.ok) {
        const error = await response.json().catch(() => ({ detail: '请求失败' }))
        throw new Error(error.detail || `HTTP error! status: ${response.status}`)
      }

      const reader = response.body?.getReader()
      if (!reader) {
        throw new Error('无法读取响应流')
      }

      const decoder = new TextDecoder()
      let buffer = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) {
          // 处理剩余的缓冲区内容
          if (buffer.trim()) {
            processEventBuffer(buffer, onMessage)
          }
          onComplete?.()
          break
        }

        buffer += decoder.decode(value, { stream: true })
        // 按双换行符分割事件（SSE 格式：data: {json}\n\n）
        const events = buffer.split('\n\n')
        // 保留最后一个不完整的事件
        buffer = events.pop() || ''

        // 处理完整的事件
        for (const event of events) {
          if (!event.trim()) continue
          processEventBuffer(event, onMessage)
        }
      }
    })
    .catch((error) => {
      if (error.name !== 'AbortError') {
        onError?.(error)
      }
    })

  // 返回取消函数
  return () => {
    abortController.abort()
  }
}

/**
 * 流式事件数据结构
 * 后端 nl2sql 流：event: thinking 时 data 含 inner_event + 原 payload；event: message_chunk 时为最终答案
 */
interface StreamEventData {
  id?: string
  object?: string
  created?: number
  conversation_id?: string
  model?: string
  choices?: Array<{
    index?: number
    delta?: { role?: string; content?: string }
    finish_reason?: string
  }>
  /** thinking 包装时的内部事件类型：message_chunk | tool_calls | tool_call_chunks | tool_call_result */
  inner_event?: string
  /** 直接内容（thinking / message_chunk 等） */
  content?: string
  tool_calls?: any[]
  tool_call_chunks?: any[]
  tool_call_id?: string
  error?: string
  thread_id?: string
}

/**
 * 发送 nl2sql 对话请求（流式响应）
 * 
 * 根据后端新的流式输出格式重构：
 * - 后端使用 SSE 格式：data: {json}\n\n
 * - 事件类型通过解析 JSON 中的字段判断
 * - 内容从 choices[0].delta.content 中提取
 * - 支持的事件类型：message_chunk, tool_calls, tool_call_chunks, tool_call_result, interrupt, error
 */
export function sendNl2SqlChatMessageStream(
  request: ChatRequest,
  onMessage: (chunk: string) => void,
  onError?: (error: Error) => void,
  onComplete?: () => void
): () => void {
  const abortController = new AbortController()

  const body: Record<string, unknown> = {
    query: request.query,
    thread_id: request.thread_id,
    datasource_id: request.datasource_id,
  }
  if (request.datasource_id == null) {
    onError?.(new Error('nl2sql 流式接口需要提供 datasource_id，请先选择数据源'))
    return () => {}
  }
  request(`${API_BASE_URL}/nl2sql/chat/stream`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(body),
    signal: abortController.signal,
  })
    .then(async (response) => {
      if (!response.ok) {
        const error = await response.json().catch(() => ({ detail: '请求失败' }))
        throw new Error(error.detail || `HTTP error! status: ${response.status}`)
      }

      const reader = response.body?.getReader()
      if (!reader) {
        throw new Error('无法读取响应流')
      }

      const decoder = new TextDecoder()
      let buffer = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) {
          // 处理剩余的缓冲区内容
          if (buffer.trim()) {
            processEventBuffer(buffer, onMessage)
          }
          onComplete?.()
          break
        }

        buffer += decoder.decode(value, { stream: true })
        // 按双换行符分割事件（SSE 格式：data: {json}\n\n）
        const events = buffer.split('\n\n')
        // 保留最后一个不完整的事件
        buffer = events.pop() || ''

        // 处理完整的事件
        for (const event of events) {
          if (!event.trim()) continue
          processEventBuffer(event, onMessage)
        }
      }
    })
    .catch((error) => {
      if (error.name !== 'AbortError') {
        onError?.(error)
      }
    })

  // 返回取消函数
  return () => {
    abortController.abort()
  }
}

/** 工具名到中文（与后端一致，用于 thinking 中工具调用转文本） */
const TOOL_LABELS: Record<string, string> = {
  schema_linker_tool: '模式链接',
  sql_generator_tool: 'SQL 生成与执行',
  explore_column_values: '列值探索',
}

function formatToolCallToText(parsed: StreamEventData): string {
  const inner = parsed.inner_event
  const content = parsed.content ?? ''
  if (inner === 'message_chunk' && content) return content
  if (inner === 'tool_call_result') {
    return content ? `【工具返回】${content}` : '【工具已执行】'
  }
  const list = parsed.tool_calls ?? parsed.tool_call_chunks ?? []
  if (list.length === 0) return content
  const lines: string[] = []
  for (const tc of list) {
    const name = (tc as { name?: string }).name ?? ''
    const label = TOOL_LABELS[name] || name
    const args = (tc as { args?: string }).args
    const argsStr = typeof args === 'string' && args.length > 0 && args.length < 300 ? args : (args ? '...' : '')
    lines.push(`【调用 ${label}】${argsStr ? ` ${argsStr}` : ''}`)
  }
  return lines.join('\n') || content
}

/**
 * 处理单个 SSE 事件
 * 后端 nl2sql 流格式：event: thinking / message_chunk / usage / error，data: {json}
 * - thinking: data 含 inner_event（message_chunk|tool_calls|tool_call_chunks|tool_call_result）及 content 等
 * - message_chunk: 最终答案内容，data 含 content
 */
function processEventBuffer(eventBuffer: string, onMessage: (chunk: string) => void) {
  const lines = eventBuffer.split('\n')
  let eventType = ''
  let eventData = ''

  for (const line of lines) {
    if (line.startsWith('event: ')) eventType = line.slice(7).trim()
    else if (line.startsWith('data: ')) eventData = line.slice(6).trim()
  }

  if (eventData === '[DONE]' || !eventData) return

  try {
    const parsed: StreamEventData = JSON.parse(eventData)

    if (parsed.error) {
      onMessage(JSON.stringify({ error: parsed.error }))
      return
    }

    const contentFromDelta =
      parsed.choices && parsed.choices.length > 0 ? parsed.choices[0].delta?.content : undefined
    const content = parsed.content ?? contentFromDelta ?? ''

    // 后端统一把 messages/custom 包装为 event: thinking，data 含 inner_event
    if (eventType === 'thinking') {
      const text = formatToolCallToText(parsed)
      if (text) onMessage(text)
      return
    }

    // 未带 event 行时按数据结构推断（兼容旧格式）
    if (!eventType) {
      if (parsed.tool_call_id) eventType = 'tool_call_result'
      else if (parsed.tool_calls) eventType = 'tool_calls'
      else if (parsed.tool_call_chunks) eventType = 'tool_call_chunks'
      else if (parsed.inner_event) eventType = 'thinking'
      else if (content) eventType = 'message_chunk'
    }

    if (eventType === 'thinking') {
      const text = formatToolCallToText(parsed)
      if (text) onMessage(text)
      return
    }

    // 最终答案：event: message_chunk（未包装），直接是正文
    if (eventType === 'message_chunk' && content) {
      onMessage(content)
      return
    }

    if (eventType === 'tool_call_result' && content) {
      onMessage(content)
      return
    }
    if ((eventType === 'tool_calls' || eventType === 'tool_call_chunks') && content) {
      onMessage(content)
      return
    }
    if (eventType === 'interrupt') {
      const interruptContent = parsed.content ?? content
      if (interruptContent) onMessage(interruptContent)
      return
    }

    if (content) onMessage(content)
  } catch {
    if (eventData && eventData !== '[DONE]') {
      console.warn('Failed to parse event data as JSON:', eventData)
    }
  }
}

/**
 * 统一的对话请求函数（流式响应）
 * 首页「运行」跳转对话页后发送首条消息即使用此函数，nl2sql 模式对接 POST /api/nl2sql/chat/stream
 * 根据模式自动选择调用 data_agent 或 nl2sql 接口
 */
export function sendChatMessageStream(
  mode: 'agent' | 'nl2sql',
  request: ChatRequest,
  onMessage: (chunk: string) => void,
  onError?: (error: Error) => void,
  onComplete?: () => void
): () => void {
  if (mode === 'agent') {
    return sendDataAgentChatMessageStream(request, onMessage, onError, onComplete)
  } else {
    return sendNl2SqlChatMessageStream(request, onMessage, onError, onComplete)
  }
}

