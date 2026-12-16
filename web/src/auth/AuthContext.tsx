import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useCallback, useMemo, useState, type ReactNode } from 'react'
import { api, hasToken, setToken } from '../lib/api'
import type { TokenResponse } from '../lib/types'
import { AuthContext, type AuthValue } from './context'

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient()
  // Bumped after sign-in/out so the "who am I" query re-runs with the new token.
  const [version, setVersion] = useState(0)

  const me = useQuery({
    queryKey: ['me', version],
    queryFn: api.me,
    enabled: hasToken(),
    retry: false,
  })

  const accept = useCallback((res: TokenResponse) => {
    setToken(res.access_token)
    setVersion((v) => v + 1)
  }, [])

  const signOut = useCallback(() => {
    setToken(null)
    queryClient.removeQueries({ queryKey: ['savedSearches'] })
    setVersion((v) => v + 1)
  }, [queryClient])

  const value = useMemo<AuthValue>(
    () => ({
      user: hasToken() ? (me.data ?? null) : null,
      loading: hasToken() && me.isPending,
      signIn: async (email, password) => accept(await api.login(email, password)),
      register: async (email, password) => accept(await api.register(email, password)),
      signInAsDemo: async () => accept(await api.demo()),
      signOut,
    }),
    [me.data, me.isPending, accept, signOut],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
