import { useState } from 'react'

export default function DeleteVM({
  vm, onDelete, onCancel, disabled
}) {
  const [confirmation, setConfirmation] = useState('')
  const [deleteStorage, setDeleteStorage] = useState(false)

  function submit(event) {
    event.preventDefault()

    if (confirmation !== vm.name || disabled) return

    onDelete(vm, confirmation, deleteStorage)
  }

  return (
    <form onSubmit={submit}
          className="bg-slate-900 border border-red-900
                     rounded-xl p-6 mb-6">

      <h3 className="text-xl font-semibold text-red-400 mb-4">
        Supprimer {vm.name}
      </h3>

      <p className="text-slate-400 text-sm mb-5">
        Cette operation supprime la definition de la VM.
      </p>

      <fieldset disabled={disabled}>

        <label className="flex items-center gap-3 mb-4">
          <input
            type="checkbox"
            checked={deleteStorage}
            onChange={e => setDeleteStorage(e.target.checked)}
            className="accent-red-600"
          />
          Supprimer egalement les fichiers de stockage
        </label>

        <p className="text-sm text-amber-400 mb-5">
          {deleteStorage
            ? 'Attention : les donnees seront perdues definitivement.'
            : 'Les disques seront conserves et occuperont toujours le quota.'}
        </p>

        <label className="block text-sm mb-2">
          Saisissez {vm.name} pour confirmer
        </label>

        <input
          value={confirmation}
          onChange={e => setConfirmation(e.target.value)}
          autoComplete="off"
          required
          className="w-full bg-slate-950 border
                     border-slate-700 rounded-lg p-3 mb-5"
        />

        <div className="flex gap-3">
          <button
            type="submit"
            disabled={disabled || confirmation !== vm.name}
            className="bg-red-700 hover:bg-red-600
                       rounded-lg px-5 py-3
                       disabled:opacity-30">
            Supprimer definitivement
          </button>

          <button
            type="button"
            onClick={onCancel}
            className="bg-slate-800 hover:bg-slate-700
                       rounded-lg px-5 py-3">
            Annuler
          </button>
        </div>

      </fieldset>
    </form>
  )
}
