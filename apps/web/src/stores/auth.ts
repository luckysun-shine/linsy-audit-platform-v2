import { reactive, readonly } from 'vue'
import { authApi, type CurrentUser } from '@/api/auth'
import { getToken, removeToken, setToken } from '@/utils/auth'

const state = reactive<{ user: CurrentUser | null; ready: boolean }>({ user: null, ready: false })
let restoring: Promise<boolean> | null = null

async function login(username: string, password: string) {
  const { data } = await authApi.login(username, password)
  setToken(data.accessToken); state.user = data.user; state.ready = true
}
async function restore() {
  if (state.ready) return Boolean(state.user)
  if (restoring) return restoring
  restoring = (async () => {
    try {
      if (getToken()) state.user = (await authApi.me()).data
      else { const { data } = await authApi.refresh(); setToken(data.accessToken); state.user = data.user }
      return true
    } catch { removeToken(); state.user = null; return false }
    finally { state.ready = true; restoring = null }
  })()
  return restoring
}
async function logout() {
  try { await authApi.logout() } finally { removeToken(); state.user = null; state.ready = true }
}
function can(code?: string) { return !code || Boolean(state.user?.permissions.includes('*') || state.user?.permissions.includes(code)) }
function isPlatformAdmin() {
  const user = state.user
  if (!user) return false
  if (user.permissions.includes('*') || user.permissions.includes('system:sync:read')) return true
  return user.roles.some(role => ['platform_admin', 'admin', 'test_admin'].includes(role.code) || role.name.includes('管理员'))
}

export const authStore = { state: readonly(state), login, restore, logout, can, isPlatformAdmin }
