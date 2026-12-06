import { useCallback, useEffect, useRef, useState } from 'react'
import { AlertTriangle, ChevronLeft, ChevronRight, Inbox, Loader2, X } from 'lucide-react'
import { api } from '../lib/api'

export function Spinner({ label = 'Loading…' }) {
  return <div className="state"><Loader2 className="spin" size={22} /><span>{label}</span></div>
}
export function ErrorBox({ error, onRetry }) {
  return (
    <div className="state error">
      <AlertTriangle size={22} /><span>{error?.message || String(error)}</span>
      {onRetry && <button className="btn" onClick={onRetry}>Try again</button>}
    </div>
  )
}
export function Empty({ title, hint, action }) {
  return (
    <div className="state"><Inbox size={28} /><strong>{title}</strong>{hint && <span className="muted">{hint}</span>}{action}</div>
  )
}
export function PageHeader({ title, subtitle, children }) {
  return (
    <div className="page-head">
      <div><h1>{title}</h1>{subtitle && <p className="muted">{subtitle}</p>}</div>
      <div className="actions">{children}</div>
    </div>
  )
}
const BADGE = {
  Paid: 'green', Received: 'green', Completed: 'blue', 'Partially Paid': 'amber', 'Partially Received': 'amber',
  Pending: 'amber', Draft: 'gray', Cancelled: 'red', ok: 'green', low: 'amber', out: 'red', Unpaid: 'red', Partial: 'amber',
  in: 'green', out_: 'red', adjustment: 'blue', Active: 'green', Inactive: 'gray',
}
const LABEL = { ok: 'In Stock', low: 'Low Stock', out: 'Out of Stock', in: 'Stock In', adjustment: 'Adjustment' }
export const Badge = ({ value, tone }) => <span className={`badge ${tone || BADGE[value] || 'gray'}`}>{LABEL[value] || value}</span>

export function Modal({ title, onClose, children, wide, footer }) {
  useEffect(() => {
    const f = (e) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', f)
    return () => window.removeEventListener('keydown', f)
  }, [onClose])
  return (
    <div className="overlay" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className={`modal ${wide ? 'wide' : ''}`} role="dialog" aria-modal="true" aria-label={title}>
        <div className="modal-head"><h2>{title}</h2><button className="icon-btn" onClick={onClose} aria-label="Close"><X size={18} /></button></div>
        <div className="modal-body">{children}</div>
        {footer && <div className="modal-foot">{footer}</div>}
      </div>
    </div>
  )
}
export function Confirm({ title, message, confirmLabel = 'Confirm', danger, onConfirm, onClose }) {
  const [busy, setBusy] = useState(false)
  return (
    <Modal title={title} onClose={onClose} footer={<>
      <button className="btn" onClick={onClose}>Cancel</button>
      <button className={`btn ${danger ? 'danger' : 'primary'}`} disabled={busy}
        onClick={async () => { setBusy(true); try { await onConfirm() } finally { setBusy(false) } }}>{busy ? 'Working…' : confirmLabel}</button>
    </>}><p>{message}</p></Modal>
  )
}
export function Field({ label, error, hint, children, required }) {
  return (
    <label className="field">
      <span>{label}{required && <b className="req"> *</b>}</span>
      {children}
      {hint && !error && <small className="muted">{hint}</small>}
      {error && <small className="err">{error}</small>}
    </label>
  )
}
export const Input = ({ label, error, hint, required, ...p }) => (
  <Field label={label} error={error} hint={hint} required={required}><input {...p} required={required} /></Field>
)
export const Select = ({ label, error, children, required, ...p }) => (
  <Field label={label} error={error} required={required}><select {...p} required={required}>{children}</select></Field>
)

export function DataTable({ columns, rows, loading, error, onRetry, empty, onRowClick, rowKey = (r) => r.id }) {
  if (loading && !rows?.length) return <Spinner />
  if (error) return <ErrorBox error={error} onRetry={onRetry} />
  if (!rows?.length) return empty || <Empty title="Nothing here yet" />
  return (
    <div className="table-wrap">
      <table className={`table ${loading ? 'dim' : ''}`}>
        <thead><tr>{columns.map((c) => <th key={c.key || c.label} className={c.align}>{c.label}</th>)}</tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={rowKey(r)} onClick={onRowClick ? () => onRowClick(r) : undefined} className={onRowClick ? 'click' : ''}>
              {columns.map((c) => <td key={c.key || c.label} data-label={c.label} className={c.align}>{c.render ? c.render(r) : r[c.key]}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
export function Pager({ offset, setOffset, pageSize, total }) {
  if (total <= pageSize) return total ? <div className="pager muted">Showing {total} of {total}</div> : null
  const from = offset + 1, to = Math.min(offset + pageSize, total)
  return (
    <div className="pager">
      <span className="muted">Showing {from}–{to} of {total}</span>
      <div>
        <button className="icon-btn" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - pageSize))} aria-label="Previous"><ChevronLeft size={18} /></button>
        <button className="icon-btn" disabled={to >= total} onClick={() => setOffset(offset + pageSize)} aria-label="Next"><ChevronRight size={18} /></button>
      </div>
    </div>
  )
}

export function useDebounced(value, ms = 300) {
  const [v, setV] = useState(value)
  useEffect(() => { const t = setTimeout(() => setV(value), ms); return () => clearTimeout(t) }, [value, ms])
  return v
}

export function useList(path, params = {}, pageSize = 25) {
  const [state, set] = useState({ items: [], total: 0, loading: true, error: null, extra: null })
  const [offset, setOffset] = useState(0)
  const key = JSON.stringify(params)
  const seq = useRef(0)
  useEffect(() => { setOffset(0) }, [key])
  const load = useCallback(async () => {
    const id = ++seq.current
    set((s) => ({ ...s, loading: true, error: null }))
    try {
      const data = await api.get(path, { ...JSON.parse(key), limit: pageSize, offset })
      if (id === seq.current) set({ items: data.items, total: data.total, loading: false, error: null, extra: data })
    } catch (error) {
      if (id === seq.current) set((s) => ({ ...s, loading: false, error }))
    }
  }, [path, key, offset, pageSize])
  useEffect(() => { load() }, [load])
  return { ...state, offset, setOffset, pageSize, reload: load }
}

export function useAsync(fn, deps) {
  const [s, set] = useState({ data: null, loading: true, error: null })
  const seq = useRef(0)
  const run = useCallback(async () => {
    const id = ++seq.current
    set((x) => ({ ...x, loading: true, error: null }))
    try { const data = await fn(); if (id === seq.current) set({ data, loading: false, error: null }) }
    catch (error) { if (id === seq.current) set({ data: null, loading: false, error }) }
    // eslint-disable-next-line
  }, deps)
  useEffect(() => { run() }, [run])
  return { ...s, reload: run }
}

export function SearchBox({ value, onChange, placeholder = 'Search…' }) {
  return <input className="search" type="search" value={value} placeholder={placeholder} onChange={(e) => onChange(e.target.value)} />
}
