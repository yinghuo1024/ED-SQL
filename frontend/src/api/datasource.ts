/**
 * 数据源管理 API
 */
import { request } from '@/utils/request'

export interface DataSource {
  id: number
  name: string
  type: string
  host: string
  port: number
  database_name: string
  username: string
  password?: string
  connection_url?: string
  status: string
  test_status: string
  description?: string
  creator_id?: number
  create_time?: string
  update_time?: string
}

export interface DataSourceCreate {
  name: string
  type: string
  host: string
  port: number
  database_name: string
  username: string
  password: string
  connection_url?: string
  status?: string
  description?: string
}

export interface DataSourceUpdate {
  name?: string
  type?: string
  host?: string
  port?: number
  database_name?: string
  username?: string
  password?: string
  connection_url?: string
  status?: string
  test_status?: string
  description?: string
}

const API_BASE_URL = '/api'

type GeneralResponse<T> = {
  success: boolean
  message: string
  data?: T
  error_details?: string
}

/**
 * 获取数据源列表
 */
export async function getDataSources(params?: {
  limit?: number
  offset?: number
  status?: string
}): Promise<DataSource[]> {
  const queryParams = new URLSearchParams()
  if (params?.limit) queryParams.append('limit', params.limit.toString())
  if (params?.offset) queryParams.append('offset', params.offset.toString())
  if (params?.status) queryParams.append('status', params.status)

  const response = await request(`${API_BASE_URL}/nl2sql/schema/datasource?${queryParams.toString()}`)
  if (!response.ok) {
    throw new Error('获取数据源列表失败')
  }
  const payload: GeneralResponse<DataSource[]> = await response.json()
  if (!payload.success) {
    throw new Error(payload.message || '获取数据源列表失败')
  }
  return payload.data || []
}

/**
 * 获取数据源详情
 */
export async function getDataSource(id: number): Promise<DataSource> {
  const response = await request(`${API_BASE_URL}/nl2sql/schema/datasource/${id}`)
  if (!response.ok) {
    throw new Error('获取数据源详情失败')
  }
  const payload: GeneralResponse<DataSource> = await response.json()
  if (!payload.success || !payload.data) {
    throw new Error(payload.message || '获取数据源详情失败')
  }
  return payload.data
}

/**
 * 创建数据源
 */
export async function createDataSource(data: DataSourceCreate): Promise<DataSource> {
  const response = await request(`${API_BASE_URL}/nl2sql/schema/datasource/create`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(data),
  })
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: '创建失败' }))
    throw new Error(error.detail || '创建数据源失败')
  }
  const payload: GeneralResponse<DataSource> = await response.json()
  if (!payload.success || !payload.data) {
    throw new Error(payload.message || '创建数据源失败')
  }
  return payload.data
}

/**
 * 更新数据源
 */
export async function updateDataSource(
  id: number,
  data: DataSourceUpdate
): Promise<DataSource> {
  const response = await request(`${API_BASE_URL}/nl2sql/schema/datasource/${id}`, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(data),
  })
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: '更新失败' }))
    throw new Error(error.detail || '更新数据源失败')
  }
  const payload: GeneralResponse<DataSource> = await response.json()
  if (!payload.success || !payload.data) {
    throw new Error(payload.message || '更新数据源失败')
  }
  return payload.data
}

/**
 * 删除数据源
 */
export async function deleteDataSource(id: number): Promise<void> {
  const response = await request(`${API_BASE_URL}/nl2sql/schema/datasource/${id}`, {
    method: 'DELETE',
  })
  if (!response.ok) {
    throw new Error('删除数据源失败')
  }
  const payload: GeneralResponse<void> = await response.json()
  if (!payload.success) {
    throw new Error(payload.message || '删除数据源失败')
  }
}

/**
 * 测试数据源连接
 */
export async function testDataSource(id: number): Promise<{ success: boolean; message: string }> {
  const response = await request(`${API_BASE_URL}/nl2sql/schema/datasource/${id}/test-connection`, {
    method: 'POST',
  })
  if (!response.ok) {
    throw new Error('测试连接失败')
  }
  const payload: GeneralResponse<any> = await response.json()
  return {
    success: payload.success,
    message: payload.message
  }
}

