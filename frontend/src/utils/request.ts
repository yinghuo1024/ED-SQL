/**
 * 带认证的请求封装：自动附加 Authorization: Bearer <token>，401 时清除登录态并跳转登录页
 */
import { useAuthStore } from '@/stores/auth'

export async function request(
  input: RequestInfo | URL,
  init?: RequestInit
): Promise<Response> {
  const auth = useAuthStore()
  const token = auth.token
  const headers = new Headers(init?.headers)
  if (token) {
    headers.set('Authorization', `Bearer ${token}`)
  }
  const response = await fetch(input, { ...init, headers })

  if (response.status === 401) {
    auth.logout()
    const redirect = encodeURIComponent(window.location.pathname + window.location.search)
    window.location.href = `/login?redirect=${redirect}`
    throw new Error('未登录或登录已过期')
  }

  return response
}
