const TOKEN_KEY = 'linsy_v2_access_token'

// Access tokens live only for the current browser tab. The long-lived refresh
// token is managed by the API as an HttpOnly cookie and is never readable here.
function writeSyncCookie(token: string) {
  document.cookie = token
    ? `linsy_sync_token=${encodeURIComponent(token)}; Path=/api/sync; SameSite=Lax`
    : 'linsy_sync_token=; Path=/api/sync; Max-Age=0; SameSite=Lax'
}

export function getToken(){ return sessionStorage.getItem(TOKEN_KEY) || '' }
export function setToken(token:string){ sessionStorage.setItem(TOKEN_KEY, token); writeSyncCookie(token); return token }
export function removeToken(){ sessionStorage.removeItem(TOKEN_KEY); writeSyncCookie('') }
