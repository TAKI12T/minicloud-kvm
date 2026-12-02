import { useEffect, useState } from 'react'
import { api } from './api'

function Panel({ title, children }) {
  return (
    <section className="bg-slate-900 border border-slate-800
                        rounded-xl p-5">
      <h3 className="font-semibold mb-5">{title}</h3>
      {children}
    </section>
  )
}

function Metric({ label, value }) {
  return (
    <div className="flex justify-between gap-4 py-3
                    border-b border-slate-800">
      <span className="text-sm text-slate-400">{label}</span>
      <span className="font-medium text-sm">{value}</span>
    </div>
  )
}

function Gauge({ label, used, total, unit }) {
  const percent = total > 0 ? used / total * 100 : 0

  const color = percent >= 100
    ? 'bg-red-500'
    : percent >= 80
      ? 'bg-amber-500'
      : 'bg-blue-500'

  return (
    <div className="mb-6">
      <div className="flex justify-between gap-3 mb-2 text-sm">
        <span className="text-slate-400">{label}</span>
        <span>{percent.toFixed(1)} %</span>
      </div>

      <p className="text-xl font-semibold mb-3">
        {used.toFixed(2)} / {total.toFixed(2)} {unit}
      </p>

      <div className="h-3 bg-slate-800 rounded-full
                      overflow-hidden">
        <div
          className={`h-full rounded-full ${color}`}
          style={{ width: `${Math.min(100, percent)}%` }}
        />
      </div>
    </div>
  )
}

function formatBytes(bytes) {
  if (bytes >= 1024 ** 3) {
    return `${(bytes / 1024 ** 3).toFixed(2)} Gio`
  }

  if (bytes >= 1024 ** 2) {
    return `${(bytes / 1024 ** 2).toFixed(2)} Mio`
  }

  return `${(bytes / 1024).toFixed(2)} Kio`
}

function ResourceView({ data }) {
  const { cpu, memory, vms, storage } = data

  return (
    <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">

      <Panel title="Processeur">
        <Gauge
          label="vCPU provisionnes"
          used={cpu.provisioned_vcpus}
          total={cpu.host_vcpus}
          unit="vCPU"
        />

        <Metric label="vCPU hyperviseur"
                value={cpu.host_vcpus} />

        <Metric label="vCPU provisionnes"
                value={cpu.provisioned_vcpus} />

        <Metric label="vCPU des VM actives"
                value={cpu.active_vcpus} />

        {cpu.provisioned_vcpus > cpu.host_vcpus && (
          <p className="text-amber-400 text-sm mt-4">
            Surallocation CPU autorisee.
          </p>
        )}

        <p className="text-xs text-slate-500 mt-3">
          Allocation des vCPU, pas utilisation CPU en temps reel.
        </p>
      </Panel>

      <Panel title="Memoire RAM">
        <Gauge
          label="Memoire utilisee sur l'hyperviseur"
          used={memory.used_mb / 1024}
          total={memory.total_mb / 1024}
          unit="Gio"
        />

        <Metric label="RAM disponible"
                value={`${memory.available_mb} Mio`} />

        <Metric label="Reserve de securite"
                value={`${memory.reserve_mb} Mio`} />

        <Metric label="RAM provisionnee aux VM MiniCloud"
                value={`${memory.managed_provisioned_mb} Mio`} />

        <Metric label="RAM des VM MiniCloud actives"
                value={`${memory.managed_active_mb} Mio`} />
      </Panel>

      <Panel title="Quota de stockage">
        <Gauge
          label="Capacite virtuelle provisionnee"
          used={storage.provisioned_gb}
          total={storage.quota_gb}
          unit="Gio"
        />

        <Metric label="Quota disponible"
                value={`${storage.quota_available_gb} Gio`} />

        {storage.quota_available_gb <= 0 && (
          <p className="text-amber-400 text-sm mt-4">
            Quota atteint : creation de VM bloquee.
          </p>
        )}
      </Panel>

      <Panel title="Machines virtuelles">
        <Metric label="Nombre total" value={vms.total} />
        <Metric label="VM actives" value={vms.active} />
        <Metric label="VM inactives" value={vms.inactive} />
      </Panel>

    </div>
  )
}

function StorageView({ data }) {
  return (
    <div className="space-y-5">

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">

        <Panel title="Pool de stockage">
          <Metric label="Nom du pool" value={data.pool} />

          <Metric label="Nombre de volumes"
                  value={data.volumes.length} />

          <Metric label="Espace alloue aux volumes"
                  value={`${data.allocated_gb} Gio`} />

          <Gauge
            label="Quota virtuel"
            used={data.provisioned_gb}
            total={data.quota_gb}
            unit="Gio"
          />

          <Metric label="Quota disponible"
                  value={`${data.quota_available_gb} Gio`} />
        </Panel>

        <Panel title="Stockage physique">
          <Gauge
            label="Espace physique utilise"
            used={Math.max(
              0,
              data.physical_total_gb - data.physical_available_gb
            )}
            total={data.physical_total_gb}
            unit="Gio"
          />

          <Metric label="Espace physique disponible"
                  value={`${data.physical_available_gb} Gio`} />

          <p className="text-sm text-slate-400 mt-4">
            Les disques QCOW2 utilisent le thin provisioning.
            Leur capacite virtuelle differe de leur occupation
            physique.
          </p>
        </Panel>

      </div>

      <Panel title="Inventaire des volumes">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-800 text-slate-400">
              <tr>
                <th className="p-4">Nom</th>
                <th className="p-4">Type</th>
                <th className="p-4">Capacite</th>
                <th className="p-4">Espace alloue</th>
              </tr>
            </thead>

            <tbody>
              {[...data.volumes]
                .sort((a, b) => a.name.localeCompare(b.name))
                .map(volume => (
                  <tr key={volume.name}
                      className="border-t border-slate-800">

                    <td className="p-4 whitespace-nowrap">
                      {volume.name}
                    </td>

                    <td className="p-4">
                      {volume.name.endsWith('.qcow2')
                        ? 'QCOW2'
                        : 'Cloud-init'}
                    </td>

                    <td className="p-4 whitespace-nowrap">
                      {formatBytes(volume.capacity_bytes)}
                    </td>

                    <td className="p-4 whitespace-nowrap">
                      {formatBytes(volume.allocated_bytes)}
                    </td>

                  </tr>
                ))}
            </tbody>
          </table>
        </div>
      </Panel>

    </div>
  )
}

export default function Resources({ page, session, onLogout }) {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    const controller = new AbortController()

    const endpoint = page === 'Ressources'
      ? '/resources'
      : '/storage'

    api(endpoint, {
      signal: controller.signal,
    }, session.token)
      .then(result => setData(result))
      .catch(err => {
        if (controller.signal.aborted) return

        if (err.status === 401) {
          onLogout()
          return
        }

        setError(err.message)
      })

    return () => controller.abort()
  }, [page, session.token, onLogout])

  if (error) {
    return (
      <div role="alert"
           className="bg-red-950 text-red-300 p-4 rounded-lg">
        {error}
      </div>
    )
  }

  if (!data) {
    return (
      <p className="text-slate-400">
        Chargement des ressources...
      </p>
    )
  }

  return page === 'Ressources'
    ? <ResourceView data={data} />
    : <StorageView data={data} />
}
