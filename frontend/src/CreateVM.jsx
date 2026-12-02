import { useState } from 'react'

export default function CreateVM({ onCreate, onCancel, disabled }) {
  const [name, setName] = useState('mc-vm-06')
  const [cpu, setCpu] = useState(1)
  const [ram, setRam] = useState(1024)
  const [disk, setDisk] = useState(5)

  const field = 'w-full bg-slate-950 border border-slate-700 rounded-lg p-3 mt-2'

  function submit(event) {
    event.preventDefault()

    onCreate({
      name,
      cpu: Number(cpu),
      ram_mb: Number(ram),
      disk_gb: Number(disk),
    })
  }

  return (
    <form onSubmit={submit}
          className="bg-slate-900 border border-slate-800
                     rounded-xl p-6 mb-6">

      <h3 className="text-xl font-semibold mb-2">
        Creer une machine virtuelle
      </h3>

      <p className="text-sm text-slate-400 mb-6">
        Deploiement automatique Debian 12 avec Cloud-init
      </p>

      <fieldset disabled={disabled}
                className="disabled:opacity-60">

        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">

          <label className="text-sm">
            Nom de la VM
            <input
              className={field}
              value={name}
              onChange={e => setName(e.target.value)}
              pattern="mc-[a-z0-9]+(-[a-z0-9]+)*"
              maxLength={63}
              required
            />
          </label>

          <label className="text-sm">
            Processeur
            <select className={field}
                    value={cpu}
                    onChange={e => setCpu(e.target.value)}>
              <option value="1">1 vCPU</option>
              <option value="2">2 vCPU</option>
            </select>
          </label>

          <label className="text-sm">
            Memoire RAM
            <select className={field}
                    value={ram}
                    onChange={e => setRam(e.target.value)}>
              <option value="512">512 Mio</option>
              <option value="1024">1 Gio</option>
              <option value="2048">2 Gio</option>
            </select>
          </label>

          <label className="text-sm">
            Disque virtuel (Gio)
            <input
              className={field}
              type="number"
              min="5"
              max="10"
              step="1"
              value={disk}
              onChange={e => setDisk(e.target.value)}
              required
            />
          </label>
        </div>

        <div className="bg-slate-950 rounded-lg p-4 mt-6
                        text-sm text-slate-400 space-y-2">
          <p>Systeme : Debian 12</p>
          <p>Reseau : minicloud-net</p>
          <p>Stockage : minicloud</p>
          <p>Authentification : cle publique SSH</p>
          <p>Demarrage automatique apres creation</p>
        </div>

        <div className="flex gap-3 mt-6">
          <button type="submit"
                  className="bg-blue-600 hover:bg-blue-500
                             px-5 py-3 rounded-lg">
            {disabled ? 'Veuillez patienter...' : 'Creer la VM'}
          </button>

          <button type="button"
                  onClick={onCancel}
                  className="bg-slate-800 hover:bg-slate-700
                             px-5 py-3 rounded-lg">
            Annuler
          </button>
        </div>
      </fieldset>
    </form>
  )
}
