import { useEffect, useState } from 'react'
import { api } from './api'
import CreateVM from './CreateVM'
import DeleteVM from './DeleteVM'
import Resources from './Resources'
import { NetworkView, SnapshotsView, AuditView } from './FinalPages'

function Stat({ label, value }) {
  return (
    <div className="bg-slate-900 border border-slate-800
                    rounded-xl p-5">
      <p className="text-sm text-slate-400">{label}</p>
      <p className="text-3xl font-bold mt-3">{value}</p>
    </div>
  )
}

export default function Dashboard({ session, onLogout }) {
  const [host, setHost] = useState(null)
  const [vms, setVms] = useState([])
  const [page, setPage] = useState('Dashboard')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [refresh, setRefresh] = useState(0)
  const [busy, setBusy] = useState(false)
  const [showCreate, setShowCreate] = useState(false)
  const [deleteTarget, setDeleteTarget] = useState(null)

  const isAdmin = session.user.role === 'admin'
  const [notice, setNotice] = useState('')
  const [actionError, setActionError] = useState('')

  const canOperate = ['admin', 'operator'].includes(
    session.user.role
  )

  const showActions = canOperate &&
    page === 'Machines virtuelles'

  useEffect(() => {
    const controller = new AbortController()

    const options = { signal: controller.signal }

    Promise.all([
      api('/host', options, session.token),
      api('/vms', options, session.token),
    ])
      .then(([hostData, vmData]) => {
        setHost(hostData)
        setVms(vmData)
        setError('')
      })
      .catch(err => {
        if (controller.signal.aborted) return

        if (err.status === 401) {
          onLogout()
          return
        }

        setError(err.message)
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false)
        }
      })

    return () => controller.abort()
  }, [session.token, refresh, onLogout])

  function reload() {
    setLoading(true)
    setRefresh(value => value + 1)
  }

  async function deleteVM(vm, confirmation, deleteStorage) {
    if (!isAdmin || busy || loading ||
        confirmation !== vm.name) return

    setBusy(true)
    setNotice('')
    setActionError('')

    const params = new URLSearchParams({
      confirm: confirmation,
      delete_storage: String(deleteStorage),
    })

    try {
      await api(
        `/vms/${vm.uuid}?${params}`,
        { method: 'DELETE' },
        session.token
      )

      setNotice(deleteStorage
        ? `${vm.name} et son stockage supprimes.`
        : `${vm.name} supprimee. Stockage conserve.`)

      setDeleteTarget(null)
      reload()

    } catch (err) {
      if (err.status === 401) {
        onLogout()
        return
      }

      setActionError(err.message)
      reload()
    } finally {
      setBusy(false)
    }
  }

  async function createVM(spec) {
    if (!canOperate || busy || loading) return

    if (!window.confirm(`Creer et demarrer ${spec.name} ?`)) {
      return
    }

    setBusy(true)
    setNotice('')
    setActionError('')

    try {
      await api('/vms', {
        method: 'POST',
        body: JSON.stringify(spec),
      }, session.token)

      setNotice(`${spec.name} creee et demarree.`)
      setShowCreate(false)
      reload()

    } catch (err) {
      if (err.status === 401) {
        onLogout()
        return
      }

      setActionError(err.message)
      reload()
    } finally {
      setBusy(false)
    }
  }

  async function vmAction(vm, action) {
    if (!canOperate || busy) return

    const labels = {
      start: 'Demarrer',
      stop: 'Arreter',
      reboot: 'Redemarrer',
    }

    if (!window.confirm(`${labels[action]} ${vm.name} ?`)) {
      return
    }

    setBusy(true)
    setNotice('')
    setActionError('')

    try {
      await api(
        `/vms/${vm.uuid}/${action}`,
        { method: 'POST' },
        session.token
      )

      if (action === 'stop') {
        setNotice("Demande d'arret acceptee.")

        let stopped = false

        for (let i = 0; i < 15; i++) {
          await new Promise(resolve => setTimeout(resolve, 2000))

          const current = await api(
            `/vms/${vm.uuid}`, {}, session.token
          )

          if (current.status === 'stopped') {
            stopped = true
            break
          }
        }

        setNotice(stopped
          ? `${vm.name} est arretee.`
          : "Arret en cours. Actualisez pour verifier.")
      } else if (action === 'start') {
        setNotice(`${vm.name} : demarrage accepte.`)
      } else {
        setNotice(`${vm.name} : demande de redemarrage acceptee.`)
      }

      reload()

    } catch (err) {
      if (err.status === 401) {
        onLogout()
        return
      }

      setActionError(err.message)
      reload()
    } finally {
      setBusy(false)
    }
  }

  const active = vms.filter(
    vm => vm.status === 'running'
  ).length

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">

      <header className="min-h-16 flex-wrap gap-2 py-3 border-b border-slate-800
                         bg-slate-900 flex items-center
                         justify-between px-6">
        <h1 className="text-xl font-bold text-blue-400">
          MiniCloud KVM
        </h1>

        <div className="flex items-center gap-4">
          <span className="text-sm text-slate-400">
            {session.user.username} / {session.user.role}
          </span>

          <button onClick={onLogout}
                  className="bg-slate-800 hover:bg-slate-700
                             rounded-lg px-4 py-2 text-sm">
            Deconnexion
          </button>
        </div>
      </header>

      <div className="flex flex-col md:flex-row min-h-[calc(100vh-64px)]">

        <aside className="w-full md:w-56 shrink-0 bg-slate-900
                          border-r border-slate-800 p-4">
          <p className="text-xs text-slate-500 mb-4">
            PLATEFORME
          </p>

          {['Dashboard', 'Machines virtuelles', 'Ressources', 'Stockage', 'Réseau', 'Snapshots', ...(isAdmin ? ['Audit'] : [])].map(item => (
            <button
              key={item}
              onClick={() => {
                setPage(item)
                setShowCreate(false)
                setDeleteTarget(null)
                setNotice('')
                setActionError('')
              }}
              disabled={busy}
              className={`block w-full text-left px-4 py-3
                          rounded-lg mb-2 text-sm ${
                page === item
                  ? 'bg-blue-600/20 text-blue-400'
                  : 'text-slate-400 hover:bg-slate-800'
              }`}
            >
              {item}
            </button>
          ))}

          <div className="border-t border-slate-800 mt-6 pt-4">
            <p className="text-xs text-slate-500">
              HYPERVISEUR
            </p>
            <p className="text-sm mt-2">
              {host?.hostname?.split('.')[0] || 'Non disponible'}
            </p>
          </div>
        </aside>

        <main className="flex-1 min-w-0 p-3 sm:p-6">

          <div className="flex justify-between
                          items-center mb-6">
            <div>
              <h2 className="text-2xl font-bold">{page}</h2>
              <p className="text-sm text-slate-400 mt-1">
                Administration du cloud prive
              </p>
            </div>

            <button
              onClick={reload}
              disabled={loading || busy}
              className="bg-blue-600 hover:bg-blue-500
                         px-4 py-2 rounded-lg text-sm
                         disabled:opacity-50">
              Actualiser
            </button>
          </div>

          {loading && (
            <p className="text-slate-400 mb-4">
              Chargement des donnees...
            </p>
          )}

          {error && (
            <div role="alert"
                 className="bg-red-950 text-red-300
                            p-4 rounded-lg mb-6">
              {error}
            </div>
          )}

          {notice && (
            <div role="status"
                 className="bg-blue-950 text-blue-300
                            rounded-lg p-4 mb-4">
              {notice}
            </div>
          )}

          {actionError && (
            <div role="alert"
                 className="bg-red-950 text-red-300
                            rounded-lg p-4 mb-4">
              {actionError}
            </div>
          )}

          {page === 'Machines virtuelles' && !canOperate && (
            <p className="text-slate-400 mb-4">
              Mode consultation uniquement.
            </p>
          )}

          {showActions && (
            <div className="mb-6">
              <button
                onClick={() => setShowCreate(value => !value)}
                disabled={busy || loading}
                className="bg-blue-600 hover:bg-blue-500
                           rounded-lg px-5 py-3
                           disabled:opacity-50">
                {showCreate ? 'Masquer le formulaire' : '+ Creer une VM'}
              </button>
            </div>
          )}

          {isAdmin && showActions && deleteTarget && (
            <DeleteVM
              key={deleteTarget.uuid}
              vm={deleteTarget}
              onDelete={deleteVM}
              onCancel={() => setDeleteTarget(null)}
              disabled={busy || loading}
            />
          )}

          {showActions && showCreate && !deleteTarget && (
            <CreateVM
              onCreate={createVM}
              onCancel={() => setShowCreate(false)}
              disabled={busy || loading}
            />
          )}

          {page === 'Dashboard' && (
            <div className="grid grid-cols-1 sm:grid-cols-2
                            xl:grid-cols-4 gap-4 mb-8">

              <Stat label="Machines virtuelles"
                    value={host ? vms.length : '-'} />

              <Stat label="VM actives"
                    value={host ? active : '-'} />

              <Stat label="CPU hyperviseur"
                    value={host ? `${host.cpu} vCPU` : '-'} />

              <Stat label="RAM totale"
                    value={host
                      ? `${(host.ram_mb / 1024).toFixed(1)} Gio`
                      : '-'} />
            </div>
          )}

          {page === 'Réseau' && (
            <NetworkView key={`network-${refresh}`} session={session} onLogout={onLogout} />
          )}
          {page === 'Snapshots' && (
            <SnapshotsView key={`snapshots-${refresh}`} vms={vms} session={session}
              onLogout={onLogout} setParentBusy={setBusy} />
          )}
          {page === 'Audit' && isAdmin && (
            <AuditView key={`audit-${refresh}`} session={session} onLogout={onLogout} />
          )}
          {['Ressources', 'Stockage'].includes(page) && (
            <Resources
              key={`${page}-${refresh}`}
              page={page}
              session={session}
              onLogout={onLogout}
            />
          )}

          {['Dashboard', 'Machines virtuelles'].includes(page) && (
          <section className="bg-slate-900 border
                              border-slate-800 rounded-xl
                              overflow-hidden">

            <h3 className="font-semibold p-5">
              Inventaire des machines virtuelles
            </h3>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">

                <thead className="bg-slate-800
                                  text-slate-400">
                  <tr>
                    <th className="p-4">Nom</th>
                    <th className="p-4">Etat</th>
                    <th className="p-4">CPU</th>
                    <th className="p-4">RAM</th>
                    {showActions && (
                      <th className="p-4">Actions</th>
                    )}
                  </tr>
                </thead>

                <tbody>
                  {vms.map(vm => (
                    <tr key={vm.uuid}
                        className="border-t border-slate-800">
                      <td className="p-4 font-medium whitespace-nowrap">
                        {vm.name}
                      </td>

                      <td className="p-4">
                        <span className={`px-3 py-1 rounded-full
                          text-xs ${
                          vm.status === 'running'
                            ? 'bg-green-500/10 text-green-400'
                            : 'bg-slate-800 text-slate-400'
                        }`}>
                          {vm.status}
                        </span>
                      </td>

                      <td className="p-4">{vm.cpu} vCPU</td>
                      <td className="p-4">{vm.ram_mb} Mio</td>

                      {showActions && (
                        <td className="p-4">
                          <div className="flex flex-wrap gap-2">
                            <button
                              onClick={() => vmAction(vm, 'start')}
                              disabled={busy || loading ||
                                        vm.status !== 'stopped'}
                              className="bg-green-800 hover:bg-green-700
                                         px-3 py-2 rounded-lg text-xs
                                         disabled:opacity-30">
                              Demarrer
                            </button>

                            <button
                              onClick={() => vmAction(vm, 'stop')}
                              disabled={busy || loading ||
                                        vm.status !== 'running'}
                              className="bg-red-800 hover:bg-red-700
                                         px-3 py-2 rounded-lg text-xs
                                         disabled:opacity-30">
                              Arreter
                            </button>

                            <button
                              onClick={() => vmAction(vm, 'reboot')}
                              disabled={busy || loading ||
                                        vm.status !== 'running'}
                              className="bg-blue-800 hover:bg-blue-700
                                         px-3 py-2 rounded-lg text-xs
                                         disabled:opacity-30">
                              Redemarrer
                            </button>

                            {isAdmin && (
                              <button
                                onClick={() => {
                                  setShowCreate(false)
                                  setDeleteTarget(vm)
                                }}
                                disabled={busy || loading ||
                                          vm.status !== 'stopped'}
                                className="bg-red-950 text-red-300
                                           border border-red-800
                                           px-3 py-2 rounded-lg text-xs
                                           disabled:opacity-30">
                                Supprimer
                              </button>
                            )}
                          </div>
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>

              {!loading && !error && vms.length === 0 && (
                <p className="p-5 text-slate-400">
                  Aucune machine virtuelle.
                </p>
              )}
            </div>
          </section>
          )}
        </main>
      </div>
    </div>
  )
}
