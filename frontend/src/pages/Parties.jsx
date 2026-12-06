import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Pencil, Plus, Trash2 } from 'lucide-react'
import { api } from '../lib/api'
import { fdate, money } from '../lib/format'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { Badge, Confirm, DataTable, Empty, ErrorBox, Field, Input, Modal, PageHeader, Pager, SearchBox, Spinner, useAsync, useDebounced, useList } from '../components/ui'

function PartyForm({ cfg, party, onClose, onSaved }) {
  const toast = useToast()
  const [f, setF] = useState({ name: '', contact_person: '', phone: '', email: '', address: '', gstin: '', notes: '', ...Object.fromEntries(Object.entries(party || {}).map(([k, v]) => [k, v ?? ''])) })
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const submit = async (e) => {
    e.preventDefault(); setErr(''); setBusy(true)
    const body = { name: f.name, contact_person: f.contact_person || null, phone: f.phone || null, email: f.email || null, address: f.address || null, gstin: f.gstin || null, notes: f.notes || null }
    try { party?.id ? await api.put(`/api/${cfg.path}/${party.id}`, body) : await api.post(`/api/${cfg.path}`, body); toast.success(`${cfg.label} saved`); onSaved() }
    catch (x) { setErr(x.message) } finally { setBusy(false) }
  }
  return (
    <Modal title={party?.id ? `Edit ${cfg.label.toLowerCase()}` : `Add ${cfg.label.toLowerCase()}`} onClose={onClose} wide
      footer={<><button className="btn" onClick={onClose}>Cancel</button><button form="partyform" className="btn primary" disabled={busy}>{busy ? 'Saving…' : 'Save'}</button></>}>
      <form id="partyform" onSubmit={submit} className="form-grid">
        <Input label="Name" required value={f.name} onChange={set('name')} /><Input label="Contact person" value={f.contact_person} onChange={set('contact_person')} />
        <Input label="Phone" type="tel" value={f.phone} onChange={set('phone')} /><Input label="Email" type="email" value={f.email} onChange={set('email')} />
        <Input label="GSTIN" value={f.gstin} onChange={set('gstin')} hint="15 characters, e.g. 29ABCDE1234F1Z5" />
        <div className="full"><Field label="Address"><textarea value={f.address} onChange={set('address')} /></Field></div>
        <div className="full"><Field label="Notes"><textarea value={f.notes} onChange={set('notes')} /></Field></div>
        {err && <div className="full alert err">{err}</div>}
      </form>
    </Modal>
  )
}

function Detail({ cfg, id, onClose }) {
  const { data, loading, error, reload } = useAsync(() => api.get(`/api/${cfg.path}/${id}`), [id])
  return (
    <Modal title={data?.name || cfg.label} onClose={onClose} wide>
      {loading ? <Spinner /> : error ? <ErrorBox error={error} onRetry={reload} /> : (
        <>
          <div className="grid g3" style={{ marginBottom: 16 }}>
            <div className="card"><div className="muted">{cfg.billed}</div><b style={{ fontSize: 18 }}>{money(data.total_billed)}</b></div>
            <div className="card"><div className="muted">Outstanding</div><b style={{ fontSize: 18, color: Number(data.outstanding) > 0 ? '#dc2626' : undefined }}>{money(data.outstanding)}</b></div>
            <div className="card"><div className="muted">{cfg.docs}</div><b style={{ fontSize: 18 }}>{data.doc_count}</b></div>
          </div>
          <div className="muted" style={{ whiteSpace: 'pre-line', marginBottom: 14 }}>
            {[data.contact_person && `Contact: ${data.contact_person}`, data.phone && `Phone: ${data.phone}`, data.email && `Email: ${data.email}`, data.gstin && `GSTIN: ${data.gstin}`, data.address, data.notes && `Notes: ${data.notes}`].filter(Boolean).join('\n') || 'No contact details added.'}
          </div>
          <h3>{cfg.historyTitle}</h3>
          {data.history.length === 0 ? <Empty title="No history yet" /> : (
            <div className="table-wrap"><table className="table"><thead><tr><th>Date</th><th>Number</th><th className="right">Total</th><th className="right">Outstanding</th><th>Status</th></tr></thead><tbody>
              {data.history.map((h) => <tr key={h.id}><td>{fdate(h.date)}</td><td><Link to={`/${cfg.docPath}/${h.id}`} onClick={onClose}>{h.number}</Link></td><td className="right">{money(h.total)}</td><td className="right">{money(h.outstanding)}</td><td><Badge value={h.status} /></td></tr>)}</tbody></table></div>)}
        </>)}
    </Modal>
  )
}

function PartyPage({ cfg }) {
  const { can, isAdmin } = useAuth()
  const toast = useToast()
  const [q, setQ] = useState('')
  const dq = useDebounced(q)
  const list = useList(`/api/${cfg.path}`, { q: dq })
  const [edit, setEdit] = useState(null)
  const [view, setView] = useState(null)
  const [del, setDel] = useState(null)
  const canWrite = can(`${cfg.path}.write`)
  const cols = [
    { label: 'Name', render: (p) => <><b>{p.name}</b>{p.contact_person && <div className="muted">{p.contact_person}</div>}</> },
    { label: 'Contact', render: (p) => <>{p.phone || '—'}{p.email && <div className="muted">{p.email}</div>}</> }, { label: 'GSTIN', render: (p) => p.gstin || '—' },
    { label: cfg.docs, align: 'right', key: 'doc_count' }, { label: cfg.billed, align: 'right', render: (p) => money(p.total_billed) },
    { label: 'Outstanding', align: 'right', render: (p) => <span style={{ color: Number(p.outstanding) > 0 ? '#dc2626' : undefined }}>{money(p.outstanding)}</span> },
    { label: '', align: 'right', render: (p) => <span style={{ whiteSpace: 'nowrap' }} onClick={(e) => e.stopPropagation()}>
      {canWrite && <button className="icon-btn" onClick={() => setEdit(p)} aria-label="Edit"><Pencil size={16} /></button>}
      {isAdmin && <button className="icon-btn" onClick={() => setDel(p)} aria-label="Delete"><Trash2 size={16} /></button>}</span> },
  ]
  return (
    <>
      <PageHeader title={cfg.title} subtitle={cfg.subtitle}>{canWrite && <button className="btn primary" onClick={() => setEdit({})}><Plus size={16} /> Add {cfg.label}</button>}</PageHeader>
      <div className="card flush">
        <div className="toolbar"><SearchBox value={q} onChange={setQ} placeholder={`Search ${cfg.title.toLowerCase()} by name, phone, email or GSTIN…`} /></div>
        <DataTable columns={cols} rows={list.items} loading={list.loading} error={list.error} onRetry={list.reload} onRowClick={(p) => setView(p.id)}
          empty={<Empty title={dq ? 'No matches' : `No ${cfg.title.toLowerCase()} yet`} hint={dq ? 'Try a different search.' : `Add your first ${cfg.label.toLowerCase()}.`} action={!dq && canWrite && <button className="btn primary" onClick={() => setEdit({})}>Add {cfg.label}</button>} />} />
        <Pager {...list} />
      </div>
      {edit && <PartyForm cfg={cfg} party={edit.id ? edit : null} onClose={() => setEdit(null)} onSaved={() => { setEdit(null); list.reload() }} />}
      {view && <Detail cfg={cfg} id={view} onClose={() => setView(null)} />}
      {del && <Confirm danger title={`Delete ${cfg.label.toLowerCase()}`} confirmLabel="Delete" message={`Delete “${del.name}”? Past documents keep their history. This is blocked while a balance is outstanding.`} onClose={() => setDel(null)}
        onConfirm={async () => { try { await api.del(`/api/${cfg.path}/${del.id}`); toast.success('Deleted'); setDel(null); list.reload() } catch (x) { toast.error(x.message); setDel(null) } }} />}
    </>
  )
}

export const Suppliers = () => <PartyPage cfg={{ path: 'suppliers', label: 'Supplier', title: 'Suppliers', subtitle: 'Manage your suppliers.', docs: 'Purchases', billed: 'Total purchased', historyTitle: 'Purchase history', docPath: 'purchases' }} />
export const Customers = () => <PartyPage cfg={{ path: 'customers', label: 'Customer', title: 'Customers', subtitle: 'Manage your customers.', docs: 'Sales', billed: 'Total sales', historyTitle: 'Sales history', docPath: 'sales' }} />
