import type { SearchResponse } from '../lib/types'
import { ListingCard } from './ListingCard'

interface Props {
  data: SearchResponse | undefined
  isPending: boolean
  isFetching: boolean
  error: Error | null
  selectedId: number | null
  hoveredId: number | null
  onSelect: (id: number) => void
  onHover: (id: number | null) => void
  onPage: (page: number) => void
  onRetry: () => void
}

export function ResultsList(props: Props) {
  const { data, isPending, error } = props

  let body
  if (isPending) {
    body = (
      <div className="flex flex-col gap-3" aria-busy="true" aria-label="Loading homes">
        {Array.from({ length: 4 }, (_, i) => (
          <div key={i} className="flex gap-3.5 rounded-2xl border border-slate-200 p-3">
            <div className="h-[88px] w-[112px] animate-pulse rounded-xl bg-slate-200" />
            <div className="flex flex-1 flex-col gap-2 pt-1">
              <div className="h-5 w-28 animate-pulse rounded bg-slate-200" />
              <div className="h-4 w-44 animate-pulse rounded bg-slate-200" />
              <div className="h-4 w-36 animate-pulse rounded bg-slate-200" />
            </div>
          </div>
        ))}
      </div>
    )
  } else if (error) {
    body = (
      <div role="alert" className="rounded-2xl border border-coral-400 bg-coral-100 p-4">
        <p className="font-semibold text-coral-800">Search didn&apos;t work</p>
        <p className="mt-1 text-sm text-slate-700">{error.message}</p>
        <button type="button" onClick={props.onRetry} className="mt-3 h-9 rounded-lg bg-white px-3 text-sm font-semibold text-slate-800 shadow-sm">
          Try again
        </button>
      </div>
    )
  } else if (data && data.items.length === 0) {
    body = (
      <div className="rounded-2xl border border-dashed border-slate-300 p-6 text-center">
        <p className="font-display text-lg font-bold text-slate-800">No homes match</p>
        <p className="mt-1 text-sm text-slate-600">Try a bigger area or loosen the filters.</p>
      </div>
    )
  } else if (data) {
    const pages = Math.ceil(data.total / data.page_size)
    body = (
      <>
        <ul className="flex flex-col gap-3">
          {data.items.map((listing) => (
            <li key={listing.id}>
              <ListingCard
                listing={listing}
                selected={listing.id === props.selectedId}
                hovered={listing.id === props.hoveredId}
                onSelect={props.onSelect}
                onHover={props.onHover}
              />
            </li>
          ))}
        </ul>
        {pages > 1 && (
          <nav aria-label="Result pages" className="mt-4 flex items-center justify-between">
            <button
              type="button"
              onClick={() => props.onPage(data.page - 1)}
              disabled={data.page <= 1}
              className="h-10 rounded-lg border border-slate-300 px-4 text-sm font-semibold disabled:opacity-40"
            >
              Previous
            </button>
            <span className="text-sm text-slate-600">
              Page {data.page} of {pages}
            </span>
            <button
              type="button"
              onClick={() => props.onPage(data.page + 1)}
              disabled={data.page >= pages}
              className="h-10 rounded-lg border border-slate-300 px-4 text-sm font-semibold disabled:opacity-40"
            >
              Next
            </button>
          </nav>
        )}
      </>
    )
  }

  return (
    <section aria-label="Search results" className="flex flex-col gap-3">
      <div className="flex items-baseline justify-between">
        <h1 className="font-display text-[22px] font-bold text-slate-900" aria-live="polite">
          {data ? `${data.total.toLocaleString()} ${data.total === 1 ? 'home' : 'homes'} in this area` : 'Homes in this area'}
        </h1>
        {props.isFetching && !isPending && <span className="text-xs text-slate-500">Updating…</span>}
      </div>
      {body}
    </section>
  )
}
