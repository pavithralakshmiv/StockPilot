import { useState } from 'react'
import { Pencil, Plus, Trash2 } from 'lucide-react'
import { api } from '../lib/api'
import * as sb from '../lib/supabase'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { Badge, Confirm, DataTable, Empty, ErrorBox, Field, Input, Modal, PageHeader, Select, Spinner, useAsync } from '../components/ui'
import { BUSINESS_TYPES, passwordProblem } from './Auth'

function BusinessTab() {
  const { business, refreshBusiness, isAdmin } = useAuth()
  const toast = useToast()
  const [f, setF] = useState(() => Object.fromEntries(Object.entries(business).map(([k, v]) => [k, v ?? ''])))
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const submit = async (e) => {
    e.preventDefault(); setErr(''); setBusy(true)
    try {
      await api.put('/api/business', { name: f.name, owner_name: f.owner_name, business_type: f.business_type || null, phone: f.phone || null, email: f.email || null, address: f.address || null, gstin: f.gstin || null,
        currency: f.currency, date_format: f.date_format, invoice_prefix: f.invoice_prefix, po_prefix: f.po_prefix, default_tax_rate: f.default_tax_rate, low_stock_threshold: Number(f.low_stock_threshold), terms: f.terms || null })
      await refreshBusiness(); toast.success('Settings saved')
    } catch (x) { setErr(x.message) } finally { setBusy(false) }
  }
  const dis = !isAdmin
  return (
    <form onSubmit={submit} className="card">
      <h3>Business profile</h3>
      <fieldset disabled={dis} style={{ border: 0, padding: 0, margin: 0 }}>
        <div className="form-grid">
          <Input label="Business name" required value={f.name} onChange={set('name')} /><Input label="Owner name" required value={f.owner_name} onChange={set('owner_name')} />
          <Select label="Business type" value={f.business_type} onChange={set('business_type')}><option value="">—</option>{[...new Set([f.business_type, ...BUSINESS_TYPES].filter(Boolean))].map((t) => <option key={t}>{t}</option>)}</Select>
          <Input label="Phone" value={f.phone} onChange={set('phone')} /><Input label="Email" type="email" value={f.email} onChange={set('email')} /><Input label="GSTIN" value={f.gstin} onChange={set('gstin')} />
          <div className="full"><Field label="Address"><textarea value={f.address} onChange={set('address')} /></Field></div>
          <Select label="Currency" value={f.currency} onChange={set('currency')}><option value="INR">INR (₹)</option></Select>
          <Select label="Date format" value={f.date_format} onChange={set('date_format')}><option>DD/MM/YYYY</option><option>MM/DD/YYYY</option><option>YYYY-MM-DD</option></Select>
          <Input label="Invoice prefix" value={f.invoice_prefix} onChange={set('invoice_prefix')} hint={`Next invoice: ${f.invoice_prefix}-${String((business.invoice_seq || 0) + 1).padStart(5, '0')}`} />
          <Input label="Purchase order prefix" value={f.po_prefix} onChange={set('po_prefix')} hint={`Next PO: ${f.po_prefix}-${String((business.po_seq || 0) + 1).padStart(5, '0')}`} />
          <Input label="Default GST %" type="number" min="0" max="100" step="0.01" value={f.default_tax_rate} onChange={set('default_tax_rate')} />
          <Input label="Low-stock threshold" type="number" min="0" value={f.low_stock_threshold} onChange={set('low_stock_threshold')} hint="Used when a product has no minimum stock of its own" />
          <div className="full"><Field label="Invoice terms & conditions"><textarea value={f.terms} onChange={set('terms')} /></Field></div>
        </div>
      </fieldset>
      {err && <div className="alert err" style={{ marginTop: 12 }}>{err}</div>}
      {dis ? <p className="muted" style={{ marginTop: 12 }}>Only admins can change business settings.</p> : <div style={{ marginTop: 16 }}><button className="btn primary" disabled={busy}>{busy ? 'Saving…' : 'Save changes'}</button></div>}
    </form>
  )
}

function ProfileTab() {
  const { me, business, loadMe } = useAuth()
  const toast = useToast()
  const [name, setName] = useState(business.full_name || '')
  const [cur, setCur] = useState(''); const [pw, setPw] = useState(''); const [pw2, setPw2] = useState('')
  const [err, setErr] = useState('')
  const saveName = async (e) => { e.preventDefault(); try { await api.put('/api/me/profile', { full_name: name }); await loadMe(); toast.success('Profile updated') } catch (x) { toast.error(x.message) } }
  const changePw = async (e) => {
    e.preventDefault(); setErr('')
    const p = passwordProblem(pw); if (p) return setErr(p)
    if (pw !== pw2) return setErr('New passwords do not match.')
    try {
      const s = await sb.verifyPassword(me.user.email, cur).catch(() => { throw new Error('Current password is incorrect.') })
      await sb.updatePassword(s.access_token, pw)
      setCur(''); setPw(''); setPw2(''); toast.success('Password changed')
    } catch (x) { setErr(x.message) }
  }
  return (
    <div className="grid g2">
      <form className="card" onSubmit={saveName}><h3>Your profile</h3>
        <div style={{ display: 'grid', gap: 12 }}><Input label="Email" disabled value={me.user.email || ''} /><Input label="Full name" required value={name} onChange={(e) => setName(e.target.value)} /><div><button className="btn primary">Save</button></div></div></form>
      <form className="card" onSubmit={changePw}><h3>Change password</h3>
        <div style={{ display: 'grid', gap: 12 }}><Input label="Current password" type="password" required value={cur} onChange={(e) => setCur(e.target.value)} /><Input label="New password" type="password" required value={pw} onChange={(e) => setPw(e.target.value)} /><Input label="Confirm new password" type="password" required value={pw2} onChange={(e) => setPw2(e.target.value)} />
          {err && <div className="alert err">{err}</div>}<div><button className="btn primary">Update password</button></div></div></form>
    </div>
  )
}

function StaffTab() {
  const toast = useToast()
  const { data, loading, error, reload } = useAsync(() => api.get('/api/staff'), [])
  const [inv, setInv] = useState(null)
  const [edit, setEdit] = useState(null)
  if (loading && !data) return <Spinner />
  if (error) return <ErrorBox error={error} onRetry={reload} />
  const perms = data.available_permissions
  const PermBoxes = ({ value, onChange }) => (
    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 6 }}>{perms.map((p) => (
      <label key={p} className="check"><input type="checkbox" checked={value.includes(p)} onChange={(e) => onChange(e.target.checked ? [...value, p] : value.filter((x) => x !== p))} />{p}</label>))}</div>)
  const cols = [
    { label: 'Name', render: (m) => <b>{m.full_name || '—'}{m.is_self && ' (you)'}</b> }, { label: 'Email', key: 'email' },
    { label: 'Role', render: (m) => <Badge value={m.role === 'admin' ? 'Admin' : 'Staff'} tone={m.role === 'admin' ? 'blue' : 'gray'} /> },
    { label: 'Status', render: (m) => <Badge value={m.is_active ? 'Active' : 'Inactive'} />, },
    { label: '', align: 'right', render: (m) => <button className="icon-btn" onClick={() => setEdit({ ...m })} aria-label="Edit"><Pencil size={16} /></button> },
  ]
  return (
    <>
      <div className="card flush">
        <div className="toolbar"><b style={{ flex: 1 }}>Team members</b><button className="btn primary" onClick={() => setInv({ email: '', role: 'staff', permissions: null })}><Plus size={16} /> Invite staff</button></div>
        <DataTable columns={cols} rows={data.members} empty={<Empty title="No members" />} />
      </div>
      {data.invites.length > 0 && <div className="card" style={{ marginTop: 16 }}><h3>Pending invitations</h3>
        {data.invites.map((i) => <div className="list-row" key={i.id}><div><b>{i.email}</b> <span className="muted">as {i.role}</span></div>
          <button className="btn sm" onClick={async () => { try { await api.del(`/api/staff/invites/${i.id}`); toast.success('Invitation revoked'); reload() } catch (x) { toast.error(x.message) } }}>Revoke</button></div>)}</div>}
      {inv && <Modal title="Invite staff" onClose={() => setInv(null)} footer={<><button className="btn" onClick={() => setInv(null)}>Cancel</button>
        <button className="btn primary" onClick={async () => { try { await api.post('/api/staff/invites', { email: inv.email, role: inv.role, permissions: inv.role === 'staff' ? inv.permissions ?? undefined : undefined }); toast.success('Invitation created'); setInv(null); reload() } catch (x) { toast.error(x.message) } }}>Create invitation</button></>}>
        <div style={{ display: 'grid', gap: 12 }}>
          <div className="alert warn">No email is sent automatically. Ask the person to sign up (or sign in) with exactly this email address and click “Join” on the screen that appears.</div>
          <Input label="Email" type="email" required value={inv.email} onChange={(e) => setInv({ ...inv, email: e.target.value })} />
          <Select label="Role" value={inv.role} onChange={(e) => setInv({ ...inv, role: e.target.value })}><option value="staff">Staff</option><option value="admin">Admin</option></Select>
          {inv.role === 'staff' && <Field label="Permissions (default staff set if untouched)"><PermBoxes value={inv.permissions ?? ['products.write', 'inventory.write', 'suppliers.write', 'customers.write', 'purchases.receive', 'sales.write', 'payments.write']} onChange={(v) => setInv({ ...inv, permissions: v })} /></Field>}
        </div></Modal>}
      {edit && <Modal title={`Edit ${edit.full_name || edit.email}`} onClose={() => setEdit(null)} footer={<><button className="btn" onClick={() => setEdit(null)}>Cancel</button>
        <button className="btn primary" onClick={async () => { try { await api.put(`/api/staff/${edit.id}`, { role: edit.role, is_active: edit.is_active, ...(edit.role === 'staff' ? { permissions: edit.permissions } : {}) }); toast.success('Member updated'); setEdit(null); reload() } catch (x) { toast.error(x.message) } }}>Save</button></>}>
        <div style={{ display: 'grid', gap: 12 }}>
          <Select label="Role" value={edit.role} onChange={(e) => setEdit({ ...edit, role: e.target.value })}><option value="staff">Staff</option><option value="admin">Admin</option></Select>
          <label className="check"><input type="checkbox" checked={edit.is_active} onChange={(e) => setEdit({ ...edit, is_active: e.target.checked })} /> Active (uncheck to deactivate)</label>
          {edit.role === 'staff' && <Field label="Permissions"><PermBoxes value={edit.permissions} onChange={(v) => setEdit({ ...edit, permissions: v })} /></Field>}
          <p className="muted">Admins can manage settings, staff, deletions, cancellations and reports. Staff only get the permissions ticked here.</p>
        </div></Modal>}
    </>
  )
}

function CategoriesTab() {
  const { can, isAdmin } = useAuth()
  const toast = useToast()
  const { data, loading, error, reload } = useAsync(() => api.get('/api/categories'), [])
  const [edit, setEdit] = useState(null)
  const [del, setDel] = useState(null)
  const save = async () => {
    try { edit.id ? await api.put(`/api/categories/${edit.id}`, { name: edit.name }) : await api.post('/api/categories', { name: edit.name }); toast.success('Category saved'); setEdit(null); reload() } catch (x) { toast.error(x.message) }
  }
  const cols = [{ label: 'Category', render: (c) => <b>{c.name}</b> }, { label: 'Products', align: 'right', key: 'product_count' },
    { label: '', align: 'right', render: (c) => <span>{can('products.write') && <button className="icon-btn" onClick={() => setEdit({ ...c })}><Pencil size={16} /></button>}{isAdmin && <button className="icon-btn" onClick={() => setDel(c)}><Trash2 size={16} /></button>}</span> }]
  return (
    <>
      <div className="card flush">
        <div className="toolbar"><b style={{ flex: 1 }}>Product categories</b>{can('products.write') && <button className="btn primary" onClick={() => setEdit({ name: '' })}><Plus size={16} /> Add category</button>}</div>
        <DataTable columns={cols} rows={data || []} loading={loading} error={error} onRetry={reload} empty={<Empty title="No categories yet" hint="Categories help you filter and group products." />} />
      </div>
      {edit && <Modal title={edit.id ? 'Edit category' : 'Add category'} onClose={() => setEdit(null)} footer={<><button className="btn" onClick={() => setEdit(null)}>Cancel</button><button className="btn primary" disabled={!edit.name.trim()} onClick={save}>Save</button></>}>
        <Input label="Name" autoFocus value={edit.name} onChange={(e) => setEdit({ ...edit, name: e.target.value })} /></Modal>}
      {del && <Confirm danger title="Delete category" confirmLabel="Delete" message={`Delete “${del.name}”? Categories that still contain products cannot be deleted.`} onClose={() => setDel(null)}
        onConfirm={async () => { try { await api.del(`/api/categories/${del.id}`); toast.success('Category deleted'); setDel(null); reload() } catch (x) { toast.error(x.message); setDel(null) } }} />}
    </>
  )
}

export default function Settings() {
  const { isAdmin } = useAuth()
  const tabs = [['business', 'Business profile'], ['categories', 'Categories'], ['profile', 'My account'], ...(isAdmin ? [['staff', 'Staff']] : [])]
  const [tab, setTab] = useState('business')
  return (
    <>
      <PageHeader title="Settings" subtitle="Manage your account and business settings." />
      <div className="tabs">{tabs.map(([k, l]) => <button key={k} className={tab === k ? 'on' : ''} onClick={() => setTab(k)}>{l}</button>)}</div>
      {tab === 'business' && <BusinessTab />}{tab === 'categories' && <CategoriesTab />}{tab === 'profile' && <ProfileTab />}{tab === 'staff' && isAdmin && <StaffTab />}
    </>
  )
}
