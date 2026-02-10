import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { login as apiLogin, type UserInfo } from '@/api/user'

const STORAGE_KEY = 'ed_sql_user'

function loadUser(): UserInfo | null {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (!raw) return null
    return JSON.parse(raw) as UserInfo
  } catch {
    return null
  }
}

function saveUser(user: UserInfo | null) {
  if (user == null) {
    localStorage.removeItem(STORAGE_KEY)
    return
  }
  localStorage.setItem(STORAGE_KEY, JSON.stringify(user))
}

export const useAuthStore = defineStore('auth', () => {
  const user = ref<UserInfo | null>(loadUser())

  const isLoggedIn = computed(() => user.value != null)
  const currentUserId = computed(() => user.value?.id ?? null)
  const token = computed(() => user.value?.token ?? null)

  async function login(username: string, password: string) {
    const res = await apiLogin({ username, password })
    if (!res.success || !res.data) {
      throw new Error(res.message || '登录失败')
    }
    user.value = res.data
    saveUser(res.data)
    return res.data
  }

  function setUser(info: UserInfo | null) {
    user.value = info
    saveUser(info)
  }

  function logout() {
    user.value = null
    saveUser(null)
  }

  /** 从本地恢复用户（用于刷新后保持登录） */
  function restore() {
    user.value = loadUser()
  }

  return {
    user,
    isLoggedIn,
    currentUserId,
    token,
    login,
    setUser,
    logout,
    restore,
  }
})
