import { useState, type FormEvent } from 'react'
import { useAuth } from '../auth/context'
import { Modal } from './Modal'

interface Props {
  onClose: () => void
  /** Called after a successful sign-in. Defaults to closing the dialog. */
  onSuccess?: () => void
  reason?: string
}

export function SignInDialog({ onClose, onSuccess, reason }: Props) {
  const { signIn, register, signInAsDemo } = useAuth()
  const [mode, setMode] = useState<'signin' | 'register'>('signin')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const run = async (action: () => Promise<void>) => {
    setBusy(true)
    setError(null)
    try {
      await action()
      ;(onSuccess ?? onClose)()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Something went wrong.')
    } finally {
      setBusy(false)
    }
  }

  const submit = (e: FormEvent) => {
    e.preventDefault()
    void run(() => (mode === 'signin' ? signIn(email, password) : register(email, password)))
  }

  return (
    <Modal title={mode === 'signin' ? 'Sign in' : 'Create an account'} onClose={onClose}>
      {reason && <p className="mb-4 text-sm text-slate-600">{reason}</p>}

      <button
        type="button"
        onClick={() => void run(signInAsDemo)}
        disabled={busy}
        className="h-11 w-full rounded-xl bg-ocean-700 font-semibold text-white hover:bg-ocean-800 disabled:opacity-60"
      >
        Use demo account
      </button>
      <p className="mt-1.5 text-center text-xs text-slate-500">No sign-up needed. Shared demo data.</p>

      <div className="my-4 flex items-center gap-3 text-xs text-slate-400">
        <span className="h-px flex-1 bg-slate-200" />
        or with email
        <span className="h-px flex-1 bg-slate-200" />
      </div>

      <form onSubmit={submit} className="flex flex-col gap-3">
        <div className="flex flex-col gap-1">
          <label htmlFor="email" className="text-sm font-medium text-slate-800">
            Email
          </label>
          <input id="email" type="email" required autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} className="h-11 rounded-lg border border-slate-300 px-3" />
        </div>
        <div className="flex flex-col gap-1">
          <label htmlFor="password" className="text-sm font-medium text-slate-800">
            Password
          </label>
          <input
            id="password"
            type="password"
            required
            minLength={mode === 'register' ? 10 : undefined}
            autoComplete={mode === 'signin' ? 'current-password' : 'new-password'}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="h-11 rounded-lg border border-slate-300 px-3"
          />
          {mode === 'register' && <span className="text-xs text-slate-500">At least 10 characters.</span>}
        </div>
        {error && (
          <p role="alert" className="rounded-lg bg-coral-100 px-3 py-2 text-sm text-coral-800">
            {error}
          </p>
        )}
        <button type="submit" disabled={busy} className="h-11 rounded-xl border border-slate-300 font-semibold text-slate-900 hover:border-ocean-700 disabled:opacity-60">
          {mode === 'signin' ? 'Sign in' : 'Create account'}
        </button>
      </form>

      <button
        type="button"
        onClick={() => {
          setMode(mode === 'signin' ? 'register' : 'signin')
          setError(null)
        }}
        className="mt-3 w-full text-center text-sm font-semibold text-ocean-700 hover:underline"
      >
        {mode === 'signin' ? 'New here? Create an account' : 'Have an account? Sign in'}
      </button>
    </Modal>
  )
}
