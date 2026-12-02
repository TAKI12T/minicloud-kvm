import { useState, useCallback, useEffect } from 'react'
import Dashboard from './Dashboard'
import { login, api } from './api'

export default function App() {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [session, setSession] = useState(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  async function handleLogin(event) {
    event.preventDefault()
    setError('')
    setLoading(true)

    try {
      const result = await login(username, password)

      const user = await api(
        '/auth/me',
        {},
        result.access_token
      )

      setSession({
        token: result.access_token,
        expiresAt: Date.now() + result.expires_in * 1000,
        user,
      })

      setPassword('')
    } catch (err) {
      setError(
        err.status === 401
          ? 'Identifiant ou mot de passe incorrect.'
          : 'Connexion impossible. Verifiez le serveur.'
      )
      setPassword('')
    } finally {
      setLoading(false)
    }
  }

  const logout = useCallback(() => {
    setSession(null)
    setPassword('')
    setError('')
  }, [])

  useEffect(() => {
    if (!session) return

    const timer = setTimeout(
      logout,
      Math.max(0, session.expiresAt - Date.now())
    )

    return () => clearTimeout(timer)
  }, [session, logout])

  if (session) {
    return <Dashboard session={session} onLogout={logout} />
  }

  return (
    <main className="min-h-screen flex flex-col
                     items-center justify-center p-6">

      <div className="text-center mb-8">
        <div className="bg-blue-600 rounded-xl
                        w-14 h-14 mx-auto mb-4 flex
                        items-center justify-center
                        text-xl font-bold">
          MC
        </div>

        <h1 className="text-3xl font-bold text-white">
          MiniCloud KVM
        </h1>

        <p className="text-slate-400 mt-2">
          Private Cloud Management Platform
        </p>
      </div>

      <form
        onSubmit={handleLogin}
        className="w-full max-w-md bg-slate-900
                   border border-slate-800
                   rounded-2xl p-8 shadow-xl"
      >
        <h2 className="text-xl font-semibold mb-2">
          Connexion
        </h2>

        <p className="text-slate-400 text-sm mb-6">
          Accedez a votre espace d'administration.
        </p>

        {error && (
          <div role="alert"
               className="bg-red-950 border border-red-800
                          text-red-300 p-3 rounded-lg
                          text-sm mb-4">
            {error}
          </div>
        )}

        <label htmlFor="username"
               className="block text-sm mb-2">
          Nom d'utilisateur
        </label>

        <input
          id="username"
          value={username}
          onChange={e => setUsername(e.target.value)}
          autoComplete="username"
          required
          maxLength={32}
          className="w-full bg-slate-950 border
                     border-slate-700 rounded-lg
                     p-3 mb-5 outline-none
                     focus:border-blue-500"
          placeholder="Votre identifiant"
        />

        <label htmlFor="password"
               className="block text-sm mb-2">
          Mot de passe
        </label>

        <input
          id="password"
          type="password"
          value={password}
          onChange={e => setPassword(e.target.value)}
          autoComplete="current-password"
          required
          maxLength={128}
          className="w-full bg-slate-950 border
                     border-slate-700 rounded-lg
                     p-3 mb-6 outline-none
                     focus:border-blue-500"
          placeholder="Votre mot de passe"
        />

        <button
          type="submit"
          disabled={loading}
          className="w-full bg-blue-600
                     hover:bg-blue-500 rounded-lg
                     py-3 font-semibold
                     disabled:opacity-50"
        >
          {loading ? 'Connexion...' : 'Se connecter'}
        </button>

        <p className="text-center text-xs
                      text-slate-500 mt-6">
          Authentification JWT - RBAC
        </p>
      </form>

      <p className="text-slate-600 text-xs mt-8">
        MiniCloud KVM - Plateforme privee
      </p>
    </main>
  )
}
