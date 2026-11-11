const TOKEN_KEY = 'linsy_v2_access_token'

// Access tokens live only for the current browser tab. The long-lived refresh
// token is managed by the API as an HttpOnly cookie and is never readable here.
export function getToken(){ return sessionStorage.getItem(TOKEN_KEY) || '' }
export function setToken(token:string){ sessionStorage.setItem(TOKEN_KEY, token); return token }
export function removeToken(){ sessionStorage.removeItem(TOKEN_KEY) }
