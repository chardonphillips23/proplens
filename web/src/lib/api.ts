// The one place the app talks to the API: base URL, auth token and error handling.

import type {
  CompsResponse,
  DealMemo,
  GeoJSONPolygon,
  Listing,
  ListingFilters,
  SavedSearch,
  SearchRequest,
  SearchResponse,
  TokenResponse,
  User,
} from './types'

const API_URL = (import.meta.env.VITE_API_URL ?? 'http://localhost:8000').replace(/\/$/, '')
const TOKEN_KEY = 'proplens.token'

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

// The token is kept in localStorage so a refresh keeps you signed in.
// Storage can be unavailable (private mode, embedded frames), so every access is guarded.
let token: string | null = readToken()

function readToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY)
  } catch {
    return null
  }
}

export function setToken(value: string | null): void {
  token = value
  try {
    if (value) localStorage.setItem(TOKEN_KEY, value)
    else localStorage.removeItem(TOKEN_KEY)
  } catch {
    // Not fatal: the token still works for this visit.
  }
}

export function hasToken(): boolean {
  return token !== null
}

/** FastAPI errors come as {"detail": "text"} or, for validation errors, {"detail": [{"msg": ...}]}. */
function errorMessage(status: number, body: unknown): string {
  const detail = (body as { detail?: unknown } | null)?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail) && detail.length > 0) {
    const first = detail[0] as { msg?: string }
    if (first?.msg) return first.msg.replace(/^Value error, /, '')
  }
  if (status >= 500) return 'The server had a problem. Please try again.'
  return `Request failed (${status}).`
}

async function request<T>(path: string, options: { method?: string; body?: unknown } = {}): Promise<T> {
  const headers: Record<string, string> = {}
  if (options.body !== undefined) headers['Content-Type'] = 'application/json'
  if (token) headers.Authorization = `Bearer ${token}`

  let res: Response
  try {
    res = await fetch(`${API_URL}${path}`, {
      method: options.method ?? 'GET',
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
    })
  } catch {
    throw new ApiError(0, "Can't reach the PropLens API. Is it running?")
  }

  if (res.status === 204) return undefined as T
  const body = await res.json().catch(() => null)
  if (!res.ok) {
    if (res.status === 401) setToken(null) // expired or invalid: sign out locally
    throw new ApiError(res.status, errorMessage(res.status, body))
  }
  return body as T
}

export const api = {
  search: (req: SearchRequest) => request<SearchResponse>('/listings/search', { method: 'POST', body: req }),
  listing: (id: number) => request<Listing>(`/listings/${id}`),
  comps: (id: number) => request<CompsResponse>(`/listings/${id}/comps`),

  login: (email: string, password: string) =>
    request<TokenResponse>('/auth/login', { method: 'POST', body: { email, password } }),
  register: (email: string, password: string) =>
    request<TokenResponse>('/auth/register', { method: 'POST', body: { email, password } }),
  demo: () => request<TokenResponse>('/auth/demo', { method: 'POST' }),
  me: () => request<User>('/auth/me'),

  savedSearches: () => request<SavedSearch[]>('/saved-searches'),
  createSavedSearch: (name: string, area: GeoJSONPolygon, filters: ListingFilters) =>
    request<SavedSearch>('/saved-searches', { method: 'POST', body: { name, area, filters } }),
  deleteSavedSearch: (id: number) => request<void>(`/saved-searches/${id}`, { method: 'DELETE' }),

  dealMemos: (savedSearchId: number) => request<DealMemo[]>(`/saved-searches/${savedSearchId}/deal-memos`),
  startDealScout: (savedSearchId: number) =>
    request<{ status: string; message: string }>(`/saved-searches/${savedSearchId}/deal-scout`, { method: 'POST' }),
}
