export type LedgerCellType = 'text' | 'number' | 'date' | 'status' | 'person' | 'progress' | 'money'

export interface LedgerOption {
  label: string
  value: string
  tone?: 'success' | 'warning' | 'danger' | 'info' | 'neutral'
}

export interface LedgerColumn {
  key: string
  label: string
  type?: LedgerCellType
  width?: number
  minWidth?: number
  sortable?: boolean
  editable?: boolean
  wrap?: boolean
  options?: LedgerOption[]
}

export interface LedgerRow {
  id: string | number
  [key: string]: unknown
}

export interface LedgerView {
  label: string
  value: string
  count?: number
}
