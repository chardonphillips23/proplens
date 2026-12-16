import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { Suspense, lazy, useCallback, useEffect, useMemo, useState } from 'react'
import { useAuth } from './auth/context'
import { DetailPanel } from './components/DetailPanel'
import { Header } from './components/Header'
import { ResultsList } from './components/ResultsList'
import { SaveSearchDialog, SavedSearchesDialog } from './components/SavedSearches'
import { SignInDialog } from './components/SignInDialog'
import { api } from './lib/api'
import { DEFAULT_AREA } from './lib/geo'
import type { GeoJSONPolygon, ListingFilters, SavedSearch, SortOrder } from './lib/types'
import { decodeSearch, encodeSearch } from './lib/urlState'

// The map library is large, so it loads in its own file after the page is already usable.
const MapView = lazy(() => import('./components/MapView').then((m) => ({ default: m.MapView })))

const PAGE_SIZE = 20
type Dialog = 'signin' | 'save' | 'saved' | null

/** Drop empty filters so the request and the URL only carry what was actually chosen. */
function cleanFilters(filters: ListingFilters): ListingFilters {
  return Object.fromEntries(Object.entries(filters).filter(([, v]) => v != null)) as ListingFilters
}

export default function App() {
  const initial = useMemo(() => decodeSearch(window.location.search), [])
  const [area, setArea] = useState<GeoJSONPolygon>(initial.area ?? DEFAULT_AREA)
  const [filters, setFilters] = useState<ListingFilters>(initial.filters)
  const [sort, setSort] = useState<SortOrder>(initial.sort)
  const [page, setPage] = useState(1)
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const [hoveredId, setHoveredId] = useState<number | null>(null)
  const [fitToken, setFitToken] = useState(0)
  const [dialog, setDialog] = useState<Dialog>(null)
  const [afterSignIn, setAfterSignIn] = useState<Dialog>(null)
  const [toast, setToast] = useState<string | null>(null)
  const { user } = useAuth()

  // Keep the URL in step with the search, so it can be shared or bookmarked.
  useEffect(() => {
    const query = encodeSearch({ area, filters: cleanFilters(filters), sort })
    window.history.replaceState(null, '', `${window.location.pathname}${query}`)
  }, [area, filters, sort])

  // Any change to the search starts again on page 1 with nothing selected.
  const newSearch = useCallback(() => {
    setPage(1)
    setSelectedId(null)
  }, [])
  const changeArea = useCallback(
    (next: GeoJSONPolygon) => {
      setArea(next)
      newSearch()
    },
    [newSearch],
  )
  const changeFilters = (next: ListingFilters) => {
    setFilters(next)
    newSearch()
  }
  const changeSort = (next: SortOrder) => {
    setSort(next)
    newSearch()
  }

  const search = useQuery({
    queryKey: ['search', area, cleanFilters(filters), sort, page],
    queryFn: () => api.search({ area, filters: cleanFilters(filters), sort, page, page_size: PAGE_SIZE }),
    placeholderData: keepPreviousData, // keep showing the last results while the next ones load
  })

  const listings = useMemo(() => search.data?.items ?? [], [search.data])
  const selected = listings.find((l) => l.id === selectedId) ?? null

  useEffect(() => {
    if (!toast) return
    const timer = setTimeout(() => setToast(null), 4000)
    return () => clearTimeout(timer)
  }, [toast])

  // Saving needs an account: ask to sign in first, then continue where the user was going.
  const requireUser = (next: Dialog) => {
    if (user) setDialog(next)
    else {
      setAfterSignIn(next)
      setDialog('signin')
    }
  }
  const signedIn = () => {
    setDialog(afterSignIn)
    setAfterSignIn(null)
  }

  const loadSaved = (s: SavedSearch) => {
    setArea(s.area)
    setFilters(s.filters)
    newSearch()
    setFitToken((t) => t + 1)
    setDialog(null)
    setToast(`Showing "${s.name}"`)
  }

  const closeDialog = useCallback(() => {
    setDialog(null)
    setAfterSignIn(null)
  }, [])

  return (
    <div className="flex min-h-full flex-col lg:h-full">
      <Header
        filters={filters}
        sort={sort}
        onFiltersChange={changeFilters}
        onSortChange={changeSort}
        onSaveSearch={() => requireUser('save')}
        onOpenSaved={() => requireUser('saved')}
        onSignIn={() => setDialog('signin')}
      />

      <main className="flex flex-1 flex-col lg:min-h-0 lg:flex-row">
        <div className="order-2 border-slate-200 p-4 lg:order-1 lg:w-[390px] lg:shrink-0 lg:overflow-y-auto lg:border-r">
          <ResultsList
            data={search.data}
            isPending={search.isPending}
            isFetching={search.isFetching}
            error={search.error}
            selectedId={selectedId}
            hoveredId={hoveredId}
            onSelect={setSelectedId}
            onHover={setHoveredId}
            onPage={(p) => {
              setPage(p)
              setSelectedId(null)
            }}
            onRetry={() => void search.refetch()}
          />
        </div>

        <div className="order-1 h-[52vh] min-h-[360px] lg:order-2 lg:h-auto lg:flex-1">
          <Suspense fallback={<div className="h-full w-full animate-pulse bg-ocean-50" aria-label="Loading map" />}>
            <MapView
              area={area}
              fitToken={fitToken}
              listings={listings}
              selectedId={selectedId}
              hoveredId={hoveredId}
              onSelect={setSelectedId}
              onHover={setHoveredId}
              onAreaChange={changeArea}
            />
          </Suspense>
        </div>

        <aside
          aria-label="Home details"
          className="order-3 border-t border-slate-200 bg-slate-50/70 lg:w-[360px] lg:shrink-0 lg:overflow-y-auto lg:border-l lg:border-t-0"
        >
          <DetailPanel listing={selected} onClose={() => setSelectedId(null)} />
        </aside>
      </main>

      {dialog === 'signin' && (
        <SignInDialog
          onClose={closeDialog}
          onSuccess={signedIn}
          reason={afterSignIn ? 'Sign in to save searches and get emailed when new homes match.' : undefined}
        />
      )}
      {dialog === 'save' && (
        <SaveSearchDialog
          area={area}
          filters={cleanFilters(filters)}
          onClose={closeDialog}
          onSaved={(name) => {
            setDialog(null)
            setToast(`Saved "${name}". We'll email you when new homes match.`)
          }}
        />
      )}
      {dialog === 'saved' && <SavedSearchesDialog onClose={closeDialog} onLoad={loadSaved} />}

      <div aria-live="polite" className="pointer-events-none fixed inset-x-0 bottom-5 z-40 flex justify-center px-4">
        {toast && <div className="rounded-xl bg-slate-900 px-4 py-3 text-sm font-medium text-white shadow-xl">{toast}</div>}
      </div>
    </div>
  )
}
