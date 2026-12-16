import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { api } from '../lib/api'
import type { GeoJSONPolygon, ListingFilters, SavedSearch } from '../lib/types'
import { DealScoutPanel } from './DealScout'
import { Modal } from './Modal'

function describeFilters(f: ListingFilters): string {
  const parts: string[] = []
  if (f.min_price != null) parts.push(`from $${Math.round(f.min_price / 1000)}k`)
  if (f.max_price != null) parts.push(`up to $${Math.round(f.max_price / 1000)}k`)
  if (f.min_beds != null) parts.push(`${f.min_beds}+ beds`)
  if (f.min_baths != null) parts.push(`${f.min_baths}+ baths`)
  return parts.length ? parts.join(' · ') : 'Any price and size'
}

export function SaveSearchDialog(props: {
  area: GeoJSONPolygon
  filters: ListingFilters
  onClose: () => void
  onSaved: (name: string) => void
}) {
  const queryClient = useQueryClient()
  const [name, setName] = useState('')
  const save = useMutation({
    mutationFn: () => api.createSavedSearch(name.trim(), props.area, props.filters),
    onSuccess: (saved) => {
      void queryClient.invalidateQueries({ queryKey: ['savedSearches'] })
      props.onSaved(saved.name)
    },
  })
  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (name.trim()) save.mutate()
  }

  return (
    <Modal title="Save this search" onClose={props.onClose}>
      <p className="mb-4 text-sm text-slate-600">We&apos;ll email you when new homes appear in this area that match: {describeFilters(props.filters)}. Our Deal Scout AI agent also ranks the best deals here every day.</p>
      <form onSubmit={submit} className="flex flex-col gap-3">
        <label htmlFor="search-name" className="text-sm font-medium text-slate-800">
          Name
        </label>
        <input
          id="search-name"
          required
          maxLength={100}
          placeholder="e.g. East Austin 3 bed under $500k"
          value={name}
          onChange={(e) => setName(e.target.value)}
          className="h-11 rounded-lg border border-slate-300 px-3"
        />
        {save.isError && (
          <p role="alert" className="rounded-lg bg-coral-100 px-3 py-2 text-sm text-coral-800">
            {save.error.message}
          </p>
        )}
        <button type="submit" disabled={save.isPending} className="h-11 rounded-xl bg-coral-400 font-bold text-slate-950 disabled:opacity-60">
          {save.isPending ? 'Saving…' : 'Save search'}
        </button>
      </form>
    </Modal>
  )
}

export function SavedSearchesDialog(props: { onClose: () => void; onLoad: (search: SavedSearch) => void }) {
  const queryClient = useQueryClient()
  const saved = useQuery({ queryKey: ['savedSearches'], queryFn: api.savedSearches })
  const [scoutFor, setScoutFor] = useState<number | null>(null)
  const remove = useMutation({
    mutationFn: api.deleteSavedSearch,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['savedSearches'] }),
  })

  return (
    <Modal title="Saved searches" onClose={props.onClose}>
      {saved.isPending && <div className="h-20 animate-pulse rounded-xl bg-slate-100" aria-label="Loading saved searches" />}
      {saved.isError && (
        <p role="alert" className="text-sm text-coral-800">
          {saved.error.message}
        </p>
      )}
      {saved.data && saved.data.length === 0 && (
        <p className="text-sm text-slate-600">No saved searches yet. Draw an area, set your filters and click &ldquo;Save search&rdquo;.</p>
      )}
      {saved.data && saved.data.length > 0 && (
        <ul className="flex max-h-[60vh] flex-col gap-2 overflow-y-auto">
          {saved.data.map((s) => (
            <li key={s.id} className="rounded-xl border border-slate-200 p-3">
              <div className="flex items-center justify-between gap-3">
              <div className="min-w-0">
                <p className="truncate font-semibold text-slate-900">{s.name}</p>
                <p className="text-[13px] text-slate-600">{describeFilters(s.filters)}</p>
              </div>
              <div className="flex shrink-0 gap-1.5">
                <button
                  type="button"
                  onClick={() => setScoutFor(scoutFor === s.id ? null : s.id)}
                  aria-expanded={scoutFor === s.id}
                  className="h-9 rounded-lg border border-ocean-700 px-3 text-sm font-semibold text-ocean-700"
                >
                  Deal Scout
                </button>
                <button type="button" onClick={() => props.onLoad(s)} className="h-9 rounded-lg bg-ocean-700 px-3 text-sm font-semibold text-white">
                  Open
                </button>
                <button
                  type="button"
                  onClick={() => remove.mutate(s.id)}
                  disabled={remove.isPending}
                  aria-label={`Delete ${s.name}`}
                  className="h-9 rounded-lg border border-slate-300 px-3 text-sm font-semibold text-slate-700 disabled:opacity-50"
                >
                  Delete
                </button>
              </div>
              </div>
              {scoutFor === s.id && <DealScoutPanel savedSearchId={s.id} />}
            </li>
          ))}
        </ul>
      )}
    </Modal>
  )
}
