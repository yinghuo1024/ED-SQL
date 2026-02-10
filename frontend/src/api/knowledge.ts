/**
 * 企业记忆管理 API
 */
import { request } from '@/utils/request'

export interface Example {
  id: number
  database_name: string
  query: string
  sql: string
  description?: string
  create_time?: string
  update_time?: string
}

export interface ExampleCreate {
  database_name: string
  query: string
  sql: string
  description?: string
}

export interface ExampleUpdate {
  database_name?: string
  query?: string
  sql?: string
  description?: string
}

const API_BASE_URL = '/api'

/**
 * 获取示例列表（Few-shot examples）
 */
export async function getExamples(params?: {
  limit?: number
  offset?: number
  database_name?: string
}): Promise<Example[]> {
  const queryParams = new URLSearchParams()
  if (params?.limit) queryParams.append('limit', params.limit.toString())
  if (params?.offset) queryParams.append('offset', params.offset.toString())
  if (params?.database_name) queryParams.append('database_name', params.database_name)

  const response = await request(`${API_BASE_URL}/nl2sql/few-shot?${queryParams.toString()}`)
  if (!response.ok) {
    throw new Error('获取示例列表失败')
  }
  return await response.json()
}

/**
 * 获取示例详情
 */
export async function getExample(id: number): Promise<Example> {
  const response = await request(`${API_BASE_URL}/nl2sql/few-shot/${id}`)
  if (!response.ok) {
    throw new Error('获取示例详情失败')
  }
  return await response.json()
}

/**
 * 创建示例
 */
export async function createExample(data: ExampleCreate): Promise<Example> {
  const response = await request(`${API_BASE_URL}/nl2sql/few-shot`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(data),
  })
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: '创建失败' }))
    throw new Error(error.detail || '创建示例失败')
  }
  return await response.json()
}

/**
 * 更新示例
 */
export async function updateExample(id: number, data: ExampleUpdate): Promise<Example> {
  const response = await request(`${API_BASE_URL}/nl2sql/few-shot/${id}`, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(data),
  })
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: '更新失败' }))
    throw new Error(error.detail || '更新示例失败')
  }
  return await response.json()
}

/**
 * 删除示例
 */
export async function deleteExample(id: number): Promise<void> {
  const response = await request(`${API_BASE_URL}/nl2sql/few-shot/${id}`, {
    method: 'DELETE',
  })
  if (!response.ok) {
    throw new Error('删除示例失败')
  }
}

/**
 * 根据数据库获取示例
 */
export async function getExamplesByDatabase(
  database_name: string,
  params?: {
    limit?: number
    offset?: number
  }
): Promise<Example[]> {
  const queryParams = new URLSearchParams()
  if (params?.limit) queryParams.append('limit', params.limit.toString())
  if (params?.offset) queryParams.append('offset', params.offset.toString())

  const response = await request(
    `${API_BASE_URL}/nl2sql/few-shot/database/${database_name}?${queryParams.toString()}`
  )
  if (!response.ok) {
    throw new Error('获取示例列表失败')
  }
  return await response.json()
}

