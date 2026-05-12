import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { login as loginApi, register as registerApi } from '../api/auth'

export const useAuthStore = defineStore('auth', () => {
  const token = ref(localStorage.getItem('token') || '')
  const refreshToken = ref(localStorage.getItem('refreshToken') || '')
  const username = ref(localStorage.getItem('username') || '')
  const userId = ref(localStorage.getItem('userId') || '')

  const isLoggedIn = computed(() => !!token.value)

  async function login(user: string, password: string) {
    const res = await loginApi(user, password)
    token.value = res.access_token
    refreshToken.value = res.refresh_token
    username.value = user
    localStorage.setItem('token', res.access_token)
    localStorage.setItem('refreshToken', res.refresh_token)
    localStorage.setItem('username', user)
    // 解析 user_id 从 JWT payload
    try {
      const payload = JSON.parse(atob(res.access_token.split('.')[1]))
      if (payload.user_id) {
        userId.value = payload.user_id
        localStorage.setItem('userId', payload.user_id)
      }
    } catch {}
  }

  async function register(user: string, password: string) {
    const res = await registerApi(user, password)
    userId.value = res.user_id
    localStorage.setItem('userId', res.user_id)
  }

  function logout() {
    token.value = ''
    refreshToken.value = ''
    username.value = ''
    userId.value = ''
    localStorage.removeItem('token')
    localStorage.removeItem('refreshToken')
    localStorage.removeItem('username')
    localStorage.removeItem('userId')
  }

  return { token, refreshToken, username, userId, isLoggedIn, login, register, logout }
})
