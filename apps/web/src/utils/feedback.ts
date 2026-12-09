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
