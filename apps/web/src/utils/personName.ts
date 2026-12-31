/** Strip trailing account IDs such as 生豪(2468193212965419) for business display. */
export function displayPersonName(value?: string | null) {
  const text = String(value || '').trim()
  if (!text) return ''
  return text
    .split(/[、,，/]/)
    .map(part => part.replace(/[（(]\s*[A-Za-z0-9_-]{4,}\s*[）)]/g, '').trim())
    .filter(Boolean)
    .join('、')
}

export function displayPersonInitials(value?: string | null, size = 2) {
  const name = displayPersonName(value)
  return name ? name.slice(0, size) : '—'
}
