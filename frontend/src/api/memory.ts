/**
 * 记忆管理 API（/api/memory）
 */
import { request } from '@/utils/request'

const API_BASE = '/api/memory'

export interface MemoryItem {
  id: number
  user_id: number
  session_id?: string
  memory_type: string
  content: string
  metadata?: unknown
  create_time?: string
  update_time?: string
}

export interface MemoryListResponse {
  success: boolean
  data: { items: MemoryItem[]; total: number }
  message: string
}

export interface MemoryCreatePayload {
  user_id: number
  session_id?: string
  memory_type: string
  content: string
  metadata?: unknown
}

export interface MemoryUpdatePayload {
  user_id?: number
  session_id?: string
  memory_type?: string
  content?: string
  metadata?: unknown
}

interface GeneralResponse<T = unknown> {
  success: boolean
  data: T
  message: string
}

async function handleResponse<T>(res: Response): Promise<T> {
  const json = await res.json().catch(() => ({}))
  if (!res.ok) {
    throw new Error(json.detail || json.message || `请求失败: ${res.status}`)
  }
  return json as T
}

export async function listMemories(params?: {
  limit?: number
  offset?: number
  user_id?: number
  session_id?: string
  memory_type?: string
}): Promise<{ items: MemoryItem[]; total: number }> {
  const q = new URLSearchParams()
  if (params?.limit != null) q.append('limit', String(params.limit))
  if (params?.offset != null) q.append('offset', String(params.offset))
  if (params?.user_id != null) q.append('user_id', String(params.user_id))
  if (params?.session_id) q.append('session_id', params.session_id)
  if (params?.memory_type) q.append('memory_type', params.memory_type)
  const res = await request(`${API_BASE}?${q.toString()}`)
  const body = await handleResponse<MemoryListResponse>(res)
  return body.data
}

export async function getMemory(id: number): Promise<MemoryItem> {
  const res = await request(`${API_BASE}/${id}`)
  const body = await handleResponse<GeneralResponse<MemoryItem>>(res)
  return body.data
}

export async function createMemory(
  data: MemoryCreatePayload
): Promise<MemoryItem> {
  const res = await request(API_BASE, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  })
  const body = await handleResponse<GeneralResponse<MemoryItem>>(res)
  return body.data
}

export async function updateMemory(
  id: number,
  data: MemoryUpdatePayload
): Promise<MemoryItem> {
  const res = await request(`${API_BASE}/${id}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  })
  const body = await handleResponse<GeneralResponse<MemoryItem>>(res)
  return body.data
}

export async function deleteMemory(id: number): Promise<void> {
  const res = await request(`${API_BASE}/${id}`, { method: 'DELETE' })
  await handleResponse(res)
}

export const MEMORY_TYPES = [
  { value: 'fact', label: '事实' },
  { value: 'preference', label: '偏好' },
  { value: 'summary', label: '摘要' },
  { value: 'schema', label: '模式' },
] as const
