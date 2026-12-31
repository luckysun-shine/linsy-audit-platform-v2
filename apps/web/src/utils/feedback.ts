import { ElMessage, ElMessageBox } from 'element-plus'

export function notifySuccess(message: string) {
  ElMessage({ message, type: 'success', grouping: true, duration: 2400 })
}

export function notifyInfo(message: string) {
  ElMessage({ message, type: 'info', grouping: true, duration: 2600 })
}

export function notifyWarning(message: string) {
  ElMessage({ message, type: 'warning', grouping: true, duration: 3000 })
}

export function notifyError(message: string) {
  ElMessage({ message, type: 'error', grouping: true, duration: 3600 })
}

export function notifyMessage(message: string, tone?: 'success' | 'info' | 'warning' | 'error') {
  const text = String(message || '').trim()
  if (!text) return
  if (tone === 'error') return notifyError(text)
  if (tone === 'warning') return notifyWarning(text)
  if (tone === 'info') return notifyInfo(text)
  if (tone === 'success') return notifySuccess(text)
  if (/失败|无法|错误|不能|不可|没有写入|未写入|无法访问|暂不可用/.test(text)) return notifyError(text)
  if (/请先|请填写|请选择|请确认|请完整|尚未|等待|没有可/.test(text)) return notifyWarning(text)
  if (/口径|说明|预览|尚未接入/.test(text)) return notifyInfo(text)
  return notifySuccess(text)
}

export interface ConfirmOptions {
  title: string
  message: string
  confirmText?: string
  cancelText?: string
  type?: 'warning' | 'info' | 'error' | 'success'
}

export async function confirmAction(options: ConfirmOptions): Promise<boolean> {
  try {
    await ElMessageBox.confirm(options.message, options.title, {
      confirmButtonText: options.confirmText || '确认执行',
      cancelButtonText: options.cancelText || '取消',
      type: options.type || 'warning',
      distinguishCancelAndClose: true,
    })
    return true
  } catch {
    return false
  }
}
