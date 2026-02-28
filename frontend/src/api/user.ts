/**
 * 用户与认证 API
 */
import { request } from '@/utils/request'

const API_BASE = '/api/user'

export interface UserInfo {
  id: number
  username: string
  email?: string
  status?: string
  create_time?: string
  update_time?: string
  /** 登录成功后下发的 JWT，请求需携带此 token */
  token?: string
}

export interface LoginRequest {
  username: string
  password: string
}

export interface RegisterRequest {
  username: string
  password: string
  email?: string
}

export interface LoginResponse {
  success: boolean
  data: UserInfo
  message: string
}

export interface GeneralResponse<T = unknown> {
  success: boolean
  data: T
  message: string
}

export interface UserUpdatePayload {
  username?: string
  email?: string
  password?: string
}

async function handleResponse<T>(res: Response): Promise<T> {
  const json = await res.json().catch(() => ({}))
  if (!res.ok) {
    throw new Error(json.detail || json.message || `请求失败: ${res.status}`)
  }
  return json as T
}

/**
 * 登录
 */
export async function login(data: LoginRequest): Promise<LoginResponse> {
  const res = await fetch(`${API_BASE}/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  })
  return handleResponse<LoginResponse>(res)
}

/**
 * 注册（创建用户）
 */
export async function register(data: RegisterRequest): Promise<GeneralResponse<UserInfo>> {
  const res = await fetch(API_BASE, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      username: data.username.trim(),
      password: data.password,
      ...(data.email?.trim() ? { email: data.email.trim() } : {}),
    }),
  })
  const json = await res.json().catch(() => ({}))
  if (!res.ok) {
    const msg = typeof json.detail === 'string' ? json.detail : json.message || `请求失败: ${res.status}`
    throw new Error(msg)
  }
  return json as GeneralResponse<UserInfo>
}

/**
 * 获取当前用户详情（需已登录，传用户 id）
 */
export async function getUser(userId: number): Promise<GeneralResponse<UserInfo>> {
  const res = await request(`${API_BASE}/${userId}`)
  return handleResponse<GeneralResponse<UserInfo>>(res)
}

/**
 * 更新用户信息（含改密码）
 */
export async function updateUser(
  userId: number,
  data: UserUpdatePayload
): Promise<GeneralResponse<UserInfo>> {
  const res = await request(`${API_BASE}/${userId}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  })
  return handleResponse<GeneralResponse<UserInfo>>(res)
}
