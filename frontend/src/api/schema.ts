/**
 * 表、列和样本值管理 API
 */
import { request } from '@/utils/request'

export interface Table {
  id: number
  data_source_id: number
  name: string
  name_cn?: string
  table_schema?: string
  comment?: string
  row_count?: number
  created_at?: string
  updated_at?: string
}

export interface TableCreate {
  data_source_id: number
  name: string
  name_cn?: string
  table_schema?: string
  comment?: string
  row_count?: number
}

export interface TableUpdate {
  data_source_id?: number
  name?: string
  name_cn?: string
  table_schema?: string
  comment?: string
  row_count?: number
}

export interface TableListResponse {
  items: Table[]
  total: number
  limit: number
  offset: number
}

export interface Column {
  id: number
  table_id: number
  name: string
  name_cn?: string
  data_type: string
  is_nullable?: boolean
  is_primary_key?: boolean
  is_foreign_key?: boolean
  default_value?: string
  comment?: string
  position?: number
  created_at?: string
  updated_at?: string
}

export interface ColumnCreate {
  table_id: number
  name: string
  name_cn?: string
  data_type: string
  is_nullable?: boolean
  is_primary_key?: boolean
  is_foreign_key?: boolean
  default_value?: string
  comment?: string
  position?: number
}

export interface ColumnUpdate {
  table_id?: number
  name?: string
  name_cn?: string
  data_type?: string
  is_nullable?: boolean
  is_primary_key?: boolean
  is_foreign_key?: boolean
  default_value?: string
  comment?: string
  position?: number
}

export interface ColumnListResponse {
  items: Column[]
  total: number
  limit: number
  offset: number
}

export interface Sample {
  id: string
  column_id?: number
  sample_type: 'enum' | 'random' | string
  sample_data: string
  created_at?: string
  updated_at?: string
}

export interface SampleCreate {
  column_id: number
  sample_type: 'enum' | 'random'
  sample_data: string
}

export interface SampleUpdate {
  column_id?: number
  sample_type?: 'enum' | 'random'
  sample_data?: string
}

export interface SampleListResponse {
  items: Sample[]
  total: number
  limit: number
  offset: number
}

const API_BASE_URL = '/api'

type GeneralResponse<T> = {
  success: boolean
  message: string
  data?: T
  error_details?: string
}

// ==================== 表管理 API ====================

/**
 * 获取表列表
 */
export async function getTables(params?: {
  limit?: number
  offset?: number
  data_source_id?: number
}): Promise<TableListResponse> {
  const queryParams = new URLSearchParams()
  if (params?.limit) queryParams.append('limit', params.limit.toString())
  if (params?.offset) queryParams.append('offset', params.offset.toString())
  if (params?.data_source_id) queryParams.append('data_source_id', params.data_source_id.toString())

  const response = await request(
    `${API_BASE_URL}/nl2sql/schema/table?${queryParams.toString()}`
  )
  if (!response.ok) {
    throw new Error('获取表列表失败')
  }
  const payload: GeneralResponse<Table[]> = await response.json()
  if (!payload.success) {
    throw new Error(payload.message || '获取表列表失败')
  }
  return {
    items: payload.data || [],
    total: payload.data?.length || 0,
    limit: params?.limit || 100,
    offset: params?.offset || 0
  }
}

/**
 * 获取表详情
 */
export async function getTable(id: number): Promise<Table> {
  const response = await request(`${API_BASE_URL}/nl2sql/schema/table/${id}`)
  if (!response.ok) {
    throw new Error('获取表详情失败')
  }
  const payload: GeneralResponse<Table> = await response.json()
  if (!payload.success || !payload.data) {
    throw new Error(payload.message || '获取表详情失败')
  }
  return payload.data
}

/**
 * 创建表
 */
export async function createTable(data: TableCreate): Promise<Table> {
  const response = await request(`${API_BASE_URL}/nl2sql/schema/table/create`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(data),
  })
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: '创建失败' }))
    throw new Error(error.detail || '创建表失败')
  }
  const payload: GeneralResponse<Table> = await response.json()
  if (!payload.success || !payload.data) {
    throw new Error(payload.message || '创建表失败')
  }
  return payload.data
}

/**
 * 更新表
 */
export async function updateTable(id: number, data: TableUpdate): Promise<Table> {
  const response = await request(`${API_BASE_URL}/nl2sql/schema/table/${id}`, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(data),
  })
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: '更新失败' }))
    throw new Error(error.detail || '更新表失败')
  }
  const payload: GeneralResponse<Table> = await response.json()
  if (!payload.success || !payload.data) {
    throw new Error(payload.message || '更新表失败')
  }
  return payload.data
}

/**
 * 删除表
 */
export async function deleteTable(id: number): Promise<void> {
  const response = await request(`${API_BASE_URL}/nl2sql/schema/table/${id}`, {
    method: 'DELETE',
  })
  if (!response.ok) {
    throw new Error('删除表失败')
  }
  const payload: GeneralResponse<void> = await response.json()
  if (!payload.success) {
    throw new Error(payload.message || '删除表失败')
  }
}

// ==================== 列管理 API ====================

/**
 * 获取列列表
 */
export async function getColumns(params?: {
  limit?: number
  offset?: number
  table_id?: number
}): Promise<ColumnListResponse> {
  const queryParams = new URLSearchParams()
  if (params?.limit) queryParams.append('limit', params.limit.toString())
  if (params?.offset) queryParams.append('offset', params.offset.toString())
  if (params?.table_id) queryParams.append('table_id', params.table_id.toString())

  const response = await request(`${API_BASE_URL}/nl2sql/schema/column?${queryParams.toString()}`)
  if (!response.ok) {
    throw new Error('获取列列表失败')
  }
  const payload: GeneralResponse<Column[]> = await response.json()
  if (!payload.success) {
    throw new Error(payload.message || '获取列列表失败')
  }
  return {
    items: payload.data || [],
    total: payload.data?.length || 0,
    limit: params?.limit || 100,
    offset: params?.offset || 0
  }
}

/**
 * 获取列详情
 */
export async function getColumn(id: number): Promise<Column> {
  const response = await request(`${API_BASE_URL}/nl2sql/schema/column/${id}`)
  if (!response.ok) {
    throw new Error('获取列详情失败')
  }
  const payload: GeneralResponse<Column> = await response.json()
  if (!payload.success || !payload.data) {
    throw new Error(payload.message || '获取列详情失败')
  }
  return payload.data
}

/**
 * 创建列
 */
export async function createColumn(data: ColumnCreate): Promise<Column> {
  const response = await request(`${API_BASE_URL}/nl2sql/schema/column/create`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(data),
  })
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: '创建失败' }))
    throw new Error(error.detail || '创建列失败')
  }
  const payload: GeneralResponse<Column> = await response.json()
  if (!payload.success || !payload.data) {
    throw new Error(payload.message || '创建列失败')
  }
  return payload.data
}

/**
 * 更新列
 */
export async function updateColumn(id: number, data: ColumnUpdate): Promise<Column> {
  const response = await request(`${API_BASE_URL}/nl2sql/schema/column/${id}`, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(data),
  })
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: '更新失败' }))
    throw new Error(error.detail || '更新列失败')
  }
  const payload: GeneralResponse<Column> = await response.json()
  if (!payload.success || !payload.data) {
    throw new Error(payload.message || '更新列失败')
  }
  return payload.data
}

/**
 * 删除列
 */
export async function deleteColumn(id: number): Promise<void> {
  const response = await request(`${API_BASE_URL}/nl2sql/schema/column/${id}`, {
    method: 'DELETE',
  })
  if (!response.ok) {
    throw new Error('删除列失败')
  }
  const payload: GeneralResponse<void> = await response.json()
  if (!payload.success) {
    throw new Error(payload.message || '删除列失败')
  }
}

// ==================== 样本值管理 API ====================

/**
 * 获取样本列表
 */
export async function getSamples(params?: {
  limit?: number
  offset?: number
  table_id?: number
  column_id?: number
  sample_type?: string
}): Promise<SampleListResponse> {
  const queryParams = new URLSearchParams()
  if (params?.limit) queryParams.append('limit', params.limit.toString())
  if (params?.offset) queryParams.append('offset', params.offset.toString())
  if (params?.table_id) queryParams.append('table_id', params.table_id.toString())
  if (params?.column_id) queryParams.append('column_id', params.column_id.toString())
  if (params?.sample_type) queryParams.append('sample_type', params.sample_type)

  const response = await request(`${API_BASE_URL}/nl2sql/samples?${queryParams.toString()}`)
  if (!response.ok) {
    throw new Error('获取样本列表失败')
  }
  const payload: GeneralResponse<SampleListResponse> = await response.json()
  if (!payload.success) {
    throw new Error(payload.message || '获取样本列表失败')
  }
  return payload.data ?? { items: [], total: 0, limit: params?.limit ?? 100, offset: params?.offset ?? 0 }
}

/**
 * 获取样本详情
 */
export async function getSample(id: string): Promise<Sample> {
  const response = await request(`${API_BASE_URL}/nl2sql/samples/${id}`)
  if (!response.ok) {
    throw new Error('获取样本详情失败')
  }
  const payload: GeneralResponse<Sample> = await response.json()
  if (!payload.success || !payload.data) {
    throw new Error(payload.message || '获取样本详情失败')
  }
  return payload.data
}

/**
 * 创建样本
 */
export async function createSample(data: SampleCreate): Promise<Sample> {
  const response = await request(`${API_BASE_URL}/nl2sql/samples/create`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(data),
  })
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: '创建失败' }))
    throw new Error(error.detail || '创建样本失败')
  }
  const payload: GeneralResponse<Sample> = await response.json()
  if (!payload.success || !payload.data) {
    throw new Error(payload.message || '创建样本失败')
  }
  return payload.data
}

/**
 * 更新样本
 */
export async function updateSample(id: string, data: SampleUpdate): Promise<Sample> {
  const response = await request(`${API_BASE_URL}/nl2sql/samples/${id}`, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(data),
  })
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: '更新失败' }))
    throw new Error(error.detail || '更新样本失败')
  }
  const payload: GeneralResponse<Sample> = await response.json()
  if (!payload.success || !payload.data) {
    throw new Error(payload.message || '更新样本失败')
  }
  return payload.data
}

/**
 * 删除样本
 */
export async function deleteSample(id: string): Promise<void> {
  const response = await request(`${API_BASE_URL}/nl2sql/samples/${id}`, {
    method: 'DELETE',
  })
  if (!response.ok) {
    throw new Error('删除样本失败')
  }
}

/**
 * 创建或更新样本（按 column_id + sample_type 幂等）
 */
export async function upsertSample(data: SampleCreate): Promise<Sample> {
  const response = await request(`${API_BASE_URL}/nl2sql/samples/upsert`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(data),
  })
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: '创建或更新失败' }))
    throw new Error(error.detail || '创建或更新样本失败')
  }
  const payload: GeneralResponse<Sample> = await response.json()
  if (!payload.success || !payload.data) {
    throw new Error(payload.message || '创建或更新样本失败')
  }
  return payload.data
}

/**
 * 按表ID删除该表下所有样本
 */
export async function deleteSamplesByTable(tableId: number): Promise<number> {
  const response = await request(`${API_BASE_URL}/nl2sql/samples/by_table/${tableId}`, {
    method: 'DELETE',
  })
  if (!response.ok) {
    throw new Error('按表删除样本失败')
  }
  const payload: GeneralResponse<number> = await response.json()
  if (!payload.success) {
    throw new Error(payload.message || '按表删除样本失败')
  }
  return payload.data ?? 0
}

/**
 * 按列ID删除该列下所有样本
 */
export async function deleteSamplesByColumn(columnId: number): Promise<number> {
  const response = await request(`${API_BASE_URL}/nl2sql/samples/by_column/${columnId}`, {
    method: 'DELETE',
  })
  if (!response.ok) {
    throw new Error('按列删除样本失败')
  }
  const payload: GeneralResponse<number> = await response.json()
  if (!payload.success) {
    throw new Error(payload.message || '按列删除样本失败')
  }
  return payload.data ?? 0
}

// ==================== Schema 高级功能 API ====================

/**
 * 同步数据库模式信息
 * 通过数据源进行连接，获取数据库模式信息并存储到MySQL数据库中，并进行向量化
 */
export async function syncSchema(datasourceId: number): Promise<void> {
  const response = await request(`${API_BASE_URL}/nl2sql/schema/sync/${datasourceId}`, {
    method: 'POST',
  })
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: '同步失败' }))
    throw new Error(error.detail || '数据库模式信息同步失败')
  }
  const payload: GeneralResponse<void> = await response.json()
  if (!payload.success) {
    throw new Error(payload.message || '数据库模式信息同步失败')
  }
}

/**
 * 向量化数据源
 * 对数据源进行稠密和稀疏向量化
 */
export async function vectorizeSchema(datasourceId: number): Promise<void> {
  const response = await request(`${API_BASE_URL}/nl2sql/schema/vectorize/${datasourceId}`, {
    method: 'POST',
  })
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: '向量化失败' }))
    throw new Error(error.detail || '数据源向量化失败')
  }
  const payload: GeneralResponse<void> = await response.json()
  if (!payload.success) {
    throw new Error(payload.message || '数据源向量化失败')
  }
}

/**
 * 模式链接
 * 根据查询语句进行模式链接
 */
export async function linkSchema(datasourceId: number, query: string): Promise<any> {
  const formData = new FormData()
  formData.append('query', query)

  const response = await request(`${API_BASE_URL}/nl2sql/schema/link/${datasourceId}`, {
    method: 'POST',
    body: formData,
  })
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: '模式链接失败' }))
    throw new Error(error.detail || '模式链接失败')
  }
  const payload: GeneralResponse<any> = await response.json()
  if (!payload.success) {
    throw new Error(payload.message || '模式链接失败')
  }
  return payload.data
}

/**
 * 数据库模式信息同步：通过数据源连接获取数据库模式并存储到 MySQL，并进行向量化
 */
export async function syncDataSource(datasourceId: number): Promise<void> {
  const response = await request(`${API_BASE_URL}/nl2sql/schema/sync/${datasourceId}`, {
    method: 'POST',
  })
  if (!response.ok) {
    const err = await response.json().catch(() => ({ detail: '同步失败' }))
    throw new Error(err.detail || err.message || '数据库模式同步失败')
  }
  const payload: GeneralResponse<void> = await response.json()
  if (!payload.success) {
    throw new Error(payload.message || '数据库模式同步失败')
  }
}

/**
 * 向量化数据源：对已同步的模式进行稠密/稀疏向量化
 */
export async function vectorizeDataSource(datasourceId: number): Promise<void> {
  const response = await request(`${API_BASE_URL}/nl2sql/schema/vectorize/${datasourceId}`, {
    method: 'POST',
  })
  if (!response.ok) {
    const err = await response.json().catch(() => ({ detail: '向量化失败' }))
    throw new Error(err.detail || err.message || '数据源向量化失败')
  }
  const payload: GeneralResponse<void> = await response.json()
  if (!payload.success) {
    throw new Error(payload.message || '数据源向量化失败')
  }
}

/**
 * 下载Excel模板文件
 * 返回 data/数据表结构模板.xlsx 模板文件，用于批量导入数据库表结构信息
 */
export async function downloadSchemaTemplate(): Promise<Blob> {
  const response = await request(`${API_BASE_URL}/nl2sql/schema/template`)
  if (!response.ok) {
    throw new Error('下载模板文件失败')
  }
  return await response.blob()
}

/**
 * 从Excel文件直接向量化数据表结构到Milvus
 * 支持多个数据库，每行代表一个列的定义
 */
export async function vectorizeFromExcel(file: File): Promise<void> {
  const formData = new FormData()
  formData.append('file', file)

  const response = await request(`${API_BASE_URL}/nl2sql/schema/excel`, {
    method: 'POST',
    body: formData,
  })
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: '向量化失败' }))
    throw new Error(error.detail || '从Excel向量化失败')
  }
  const payload: GeneralResponse<void> = await response.json()
  if (!payload.success) {
    throw new Error(payload.message || '从Excel向量化失败')
  }
}

