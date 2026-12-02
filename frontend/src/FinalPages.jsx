import { useEffect, useState } from 'react'
import { api } from './api'

const panel = 'bg-slate-900 border border-slate-800 rounded-xl p-4 sm:p-5'
const field = 'bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 w-full'
const btn = 'rounded-lg px-3 py-2 text-sm bg-slate-700 hover:bg-slate-600 disabled:opacity-40'
const primary = `${btn} bg-blue-700 hover:bg-blue-600`
const danger = `${btn} bg-red-900 hover:bg-red-800`

function useRemote(path, session, onLogout, revision = 0) {
  const [result, setResult] = useState(null)
  const token = session.token
  useEffect(() => {
    if (!path) return
    const controller = new AbortController()
    api(path, { signal: controller.signal }, token)
      .then(data => {
        if (!controller.signal.aborted) setResult({ path, revision, data })
      })
      .catch(err => {
        if (controller.signal.aborted) return
        if (err.status === 401) onLogout()
        else setResult({ path, revision, error: err.message })
      })
    return () => controller.abort()
  }, [path, token, onLogout, revision])
  return result?.path === path && result?.revision === revision ? result : null
}

function Feedback({ error, notice }) {
  return <>
    {error && <p role="alert" className="bg-red-950 text-red-300 p-3 rounded-lg mb-4">{error}</p>}
    {notice && <p role="status" className="bg-blue-950 text-blue-200 p-3 rounded-lg mb-4">{notice}</p>}
  </>
}
function Loading() { return <p className="text-slate-400">Chargement…</p> }
function Info({ label, value }) {
  return <div className="py-2 flex justify-between gap-4 border-b border-slate-800">
    <span className="text-slate-400 text-sm">{label}</span>
    <span className="text-sm font-medium text-right break-all">{value}</span>
  </div>
}
function yes(value) { return value ? 'Oui' : 'Non' }
function date(value) {
  if (value === undefined || value === null || value === '') return '—'
  const d = new Date(typeof value === 'number' || /^\d+$/.test(String(value)) ? Number(value) * 1000 : value)
  return Number.isNaN(d.getTime()) ? String(value) : d.toLocaleString('fr-FR')
}

export function NetworkView({ session, onLogout }) {
  const result = useRemote('/network', session, onLogout)
  if (!result) return <Loading />
  if (result.error) return <Feedback error={result.error} />
  const n = result.data
  return <div className="space-y-5">
    <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
      <section className={panel}>
        <h3 className="font-semibold mb-3">Réseau privé</h3>
        <Info label="Nom" value={n.name} />
        <Info label="Actif" value={yes(n.active)} />
        <Info label="Persistant" value={yes(n.persistent)} />
        <Info label="Démarrage automatique" value={yes(n.autostart)} />
        <Info label="Bridge" value={n.bridge} />
        <Info label="Mode" value={n.mode === 'isolated' ? 'Isolé' : n.mode} />
        <Info label="Sous-réseau" value={n.subnet} />
        <Info label="Adresse du bridge" value={n.gateway} />
      </section>
      <section className={panel}>
        <h3 className="font-semibold mb-3">DHCP et isolation</h3>
        <Info label="DHCP" value={yes(n.dhcp_enabled)} />
        <Info label="Interfaces gérées" value={n.managed_interfaces} />
        {(n.dhcp_ranges || []).map((r, i) => <Info key={i} label="Plage DHCP" value={`${r.start} – ${r.end}`} />)}
        <p className="text-sm text-slate-400 mt-4">Les VM du même réseau peuvent communiquer entre elles. Le mode isolé ne constitue pas une isolation par locataire. Les baux DHCP ne prouvent pas la disponibilité d'une VM.</p>
      </section>
    </div>
    <section className={panel}>
      <h3 className="font-semibold mb-4">Interfaces des VM MiniCloud</h3>
      <div className="overflow-x-auto"><table className="w-full text-sm text-left">
        <thead className="bg-slate-800 text-slate-400"><tr>{['VM','État','MAC','Adresse IP','Expiration du bail'].map(x => <th key={x} className="p-3 whitespace-nowrap">{x}</th>)}</tr></thead>
        <tbody>{(n.machines || []).map((m, i) => <tr key={`${m.uuid}-${m.mac}-${i}`} className="border-t border-slate-800">
          <td className="p-3 whitespace-nowrap">{m.name}</td>
          <td className="p-3">{m.active ? 'Active' : 'Arrêtée'}</td>
          <td className="p-3 font-mono whitespace-nowrap">{m.mac}</td>
          <td className="p-3 whitespace-nowrap">{m.dhcp_leases?.map(l => `${l.ip}/${l.prefix}`).join(', ') || 'Aucun bail'}</td>
          <td className="p-3">{m.dhcp_leases?.map(l => date(l.expiry_time)).join(', ') || '—'}</td>
        </tr>)}</tbody>
      </table></div>
      {!n.machines?.length && <p className="text-slate-400 mt-3">Aucune interface gérée.</p>}
    </section>
  </div>
}

export function SnapshotsView({ vms, session, onLogout, setParentBusy }) {
  const [selected, setSelected] = useState('')
  const [name, setName] = useState('avant-modification')
  const [revision, setRevision] = useState(0)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const vm = vms.find(v => v.uuid === selected) || vms[0]
  const path = vm ? `/vms/${vm.uuid}/snapshots` : null
  const result = useRemote(path, session, onLogout, revision)
  const snapshots = Array.isArray(result?.data) ? result.data : []
  const admin = session.user.role === 'admin'
  const canCreate = admin || session.user.role === 'operator'
  const ready = vm?.status === 'stopped' && !busy && result && !result.error && Array.isArray(result.data)

  async function mutate(action, snapshotName) {
    if (!ready || !vm || (action === 'create' ? !canCreate : !admin)) return
    if (action !== 'create') {
      const message = action === 'restore' ? 'Restaurer (les modifications ultérieures seront perdues)' : 'Supprimer le snapshot'
      if (window.prompt(`${message} ${snapshotName} de ${vm.name}. Saisissez le nom exact du snapshot :`) !== snapshotName) return
    } else if (!window.confirm(`Créer ${snapshotName} sur ${vm.name} ?`)) return
    setBusy(true)
    setParentBusy(true)
    setError('')
    setNotice('')
    try {
      const suffix = `/${encodeURIComponent(snapshotName)}`
      const query = `?${new URLSearchParams({ confirm: snapshotName })}`
      if (action === 'create') await api(path, { method: 'POST', body: JSON.stringify({ name: snapshotName }) }, session.token)
      else if (action === 'restore') await api(`${path}${suffix}/restore${query}`, { method: 'POST' }, session.token)
      else await api(`${path}${suffix}${query}`, { method: 'DELETE' }, session.token)
      setNotice(action === 'create' ? 'Snapshot créé.' : action === 'restore' ? 'Snapshot restauré. La VM reste arrêtée : démarrez-la pour vérifier.' : 'Snapshot supprimé.')
    } catch (err) {
      if (err.status === 401) onLogout()
      else setError(err.message)
    } finally {
      setRevision(r => r + 1)
      setBusy(false)
      setParentBusy(false)
    }
  }
  if (!vm) return <p>Aucune VM disponible.</p>
  return <div className="space-y-4">
    <section className={panel}>
      <label className="block text-sm mb-2" htmlFor="snapshot-vm">Machine virtuelle</label>
      <select id="snapshot-vm" className={field} disabled={busy} value={vm.uuid} onChange={e => { setSelected(e.target.value); setError(''); setNotice('') }}>
        {vms.map(v => <option key={v.uuid} value={v.uuid}>{v.name} — {v.status}</option>)}
      </select>
      <p className="text-sm text-slate-400 mt-3">Snapshot interne QCOW2, VM arrêtée, un snapshot maximum. Un snapshot n'est pas une sauvegarde indépendante.</p>
      {vm.status !== 'stopped' && <p className="text-amber-400 text-sm mt-3">Arrêtez la VM dans Machines virtuelles avant toute modification de snapshot.</p>}
      {!canCreate && <p className="text-slate-400 text-sm mt-3">Consultation uniquement.</p>}
    </section>
    <Feedback error={error || result?.error} notice={notice} />
    {!result && <Loading />}
    {result && !result.error && !Array.isArray(result.data) && <Feedback error="Format de réponse inattendu pour les snapshots." />}
    {canCreate && <form className={panel} onSubmit={e => { e.preventDefault(); mutate('create', name) }}>
      <h3 className="font-semibold mb-3">Créer un snapshot</h3>
      <label className="block text-sm mb-2" htmlFor="snapshot-name">Nom</label>
      <div className="flex flex-col sm:flex-row gap-2">
        <input id="snapshot-name" className={field} value={name} onChange={e => setName(e.target.value)} required maxLength={40} pattern="[a-z0-9]+(-[a-z0-9]+)*" disabled={busy} />
        <button className={primary} disabled={!ready || snapshots.length > 0}>Créer</button>
      </div>
    </form>}
    <section className={panel}>
      <h3 className="font-semibold mb-3">Snapshots de {vm.name}</h3>
      {result && !result.error && Array.isArray(result.data) && snapshots.length === 0 && <p className="text-slate-400">Aucun snapshot.</p>}
      {snapshots.map(s => <div key={s.name} className="border-t border-slate-800 py-3 flex flex-wrap items-center justify-between gap-3">
        <div><p className="font-medium">{s.name}</p><p className="text-xs text-slate-400">{s.state} · {date(s.creation_time)}</p></div>
        {admin && <div className="flex gap-2 flex-wrap">
          <button className={primary} disabled={!ready} onClick={() => mutate('restore', s.name)}>Restaurer</button>
          <button className={danger} disabled={!ready} onClick={() => mutate('delete', s.name)}>Supprimer</button>
        </div>}
      </div>)}
    </section>
  </div>
}

export function AuditView({ session, onLogout }) {
  const [actor, setActor] = useState('')
  const [status, setStatus] = useState('')
  const [query, setQuery] = useState({ actor: '', status: '', before: null })
  const [revision, setRevision] = useState(0)
  const params = new URLSearchParams({ limit: '50' })
  if (query.actor) params.set('actor', query.actor)
  if (query.status) params.set('status_code', query.status)
  if (query.before) params.set('before_id', String(query.before))
  const result = useRemote(session.user.role === 'admin' ? `/audit?${params}` : null, session, onLogout, revision)
  const data = result?.data
  if (session.user.role !== 'admin') return <Feedback error="Accès réservé à l'administrateur." />
  return <div className="space-y-4">
    <form className={panel} onSubmit={e => { e.preventDefault(); setQuery({ actor: actor.trim(), status, before: null }); setRevision(r => r + 1) }}>
      <h3 className="font-semibold mb-3">Filtres des journaux</h3>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <label className="text-sm">Utilisateur<input className={field} value={actor} onChange={e => setActor(e.target.value)} placeholder="Tous" maxLength={32} /></label>
        <label className="text-sm">Code HTTP<input className={field} type="number" min="100" max="599" value={status} onChange={e => setStatus(e.target.value)} placeholder="Tous" /></label>
      </div>
      <div className="flex flex-wrap gap-2 mt-3"><button className={primary}>Filtrer</button><button type="button" className={btn} onClick={() => { setActor(''); setStatus(''); setQuery({ actor: '', status: '', before: null }); setRevision(r => r + 1) }}>Réinitialiser</button></div>
    </form>
    <Feedback error={result?.error} />
    {!result && <Loading />}
    {data && <section className={panel}>
      <h3 className="font-semibold mb-3">Requêtes terminées ({data.count} sur cette page)</h3>
      <div className="overflow-x-auto"><table className="w-full text-sm text-left">
        <thead className="bg-slate-800 text-slate-400"><tr>{['Date','Utilisateur','Méthode','Endpoint','HTTP'].map(x => <th key={x} className="p-3">{x}</th>)}</tr></thead>
        <tbody>{(data.items || []).map(row => <tr key={row.id} className="border-t border-slate-800">
          <td className="p-3 whitespace-nowrap">{date(row.timestamp)}</td><td className="p-3">{row.actor}</td><td className="p-3">{row.method}</td>
          <td className="p-3 break-all" title={row.request_id}>{row.endpoint}</td><td className={`p-3 font-semibold ${row.status_code >= 400 ? 'text-red-400' : 'text-green-400'}`}>{row.status_code}</td>
        </tr>)}</tbody>
      </table></div>
      {!data.items?.length && <p className="text-slate-400 mt-3">Aucun résultat.</p>}
      <div className="flex flex-wrap gap-2 mt-4">
        <button className={btn} disabled={!query.before} onClick={() => setQuery(q => ({ ...q, before: null }))}>Plus récents</button>
        <button className={btn} disabled={!data.next_before_id} onClick={() => setQuery(q => ({ ...q, before: data.next_before_id }))}>Page suivante</button>
      </div>
      <p className="text-xs text-slate-500 mt-4">Les codes HTTP attestent du traitement de la requête, pas nécessairement de la fin d'une opération asynchrone. Les journaux SQLite ne sont pas immuables.</p>
    </section>}
  </div>
}
