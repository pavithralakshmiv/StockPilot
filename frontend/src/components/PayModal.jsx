import { useState } from 'react'
import { api } from '../lib/api'
import { money, today } from '../lib/format'
import { useToast } from '../context/ToastContext'
import { Input, Modal, Select } from './ui'

export const METHODS = ['Cash', 'UPI', 'Bank Transfer', 'Card', 'Other']

// Records an offline payment the owner received/made. No gateway is involved; nothing here claims an online charge.
export default function PayModal({ kind, doc, onClose, onDone }) {
  const toast = useToast()
  const [f, setF] = useState({ amount: String(doc.outstanding), method: 'Cash', reference: '', paid_on: today(), notes: '' })
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const submit = async (e) => {
    e.preventDefault(); setErr(''); setBusy(true)
    try {
      await api.post('/api/payments', { kind, doc_id: doc.id, amount: f.amount, method: f.method, reference: f.reference || null, paid_on: f.paid_on, notes: f.notes || null })
      toast.success('Payment recorded'); onDone()
    } catch (x) { setErr(x.message) } finally { setBusy(false) }
  }
  return (
    <Modal title={`Record payment — ${doc.number}`} onClose={onClose} footer={<><button className="btn" onClick={onClose}>Cancel</button><button form="payform" className="btn primary" disabled={busy}>{busy ? 'Saving…' : 'Record payment'}</button></>}>
      <p className="muted" style={{ marginBottom: 12 }}>Outstanding balance: <b>{money(doc.outstanding)}</b>. This records a payment {kind === 'sale' ? 'you received' : 'you made'}; it does not charge anyone online.</p>
      <form id="payform" onSubmit={submit} className="form-grid">
        <Input label="Amount (₹)" required type="number" min="0.01" max={doc.outstanding} step="0.01" value={f.amount} onChange={set('amount')} />
        <Select label="Method" value={f.method} onChange={set('method')}>{METHODS.map((m) => <option key={m}>{m}</option>)}</Select>
        <Input label="Reference (UTR / txn id / cheque no.)" value={f.reference} onChange={set('reference')} />
        <Input label="Payment date" type="date" required value={f.paid_on} onChange={set('paid_on')} />
        <div className="full"><Input label="Notes" value={f.notes} onChange={set('notes')} /></div>
        {err && <div className="full alert err">{err}</div>}
      </form>
    </Modal>
  )
}
