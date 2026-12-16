import { useAuth } from '../auth/context'
import type { ListingFilters, SortOrder } from '../lib/types'

interface Props {
  filters: ListingFilters
  sort: SortOrder
  onFiltersChange: (filters: ListingFilters) => void
  onSortChange: (sort: SortOrder) => void
  onSaveSearch: () => void
  onOpenSaved: () => void
  onSignIn: () => void
}

const PRICE_OPTIONS = [200_000, 300_000, 400_000, 500_000, 600_000, 800_000, 1_000_000]
const priceLabel = (v: number) => (v >= 1_000_000 ? `$${v / 1_000_000}M` : `$${v / 1000}k`)

const selectClass =
  'h-10 rounded-full border border-slate-300 bg-white pl-3 pr-8 text-sm font-medium text-slate-800 hover:border-ocean-700'

function NumberSelect(props: {
  label: string
  value: number | null | undefined
  options: number[]
  format: (v: number) => string
  anyLabel: string
  onChange: (v: number | null) => void
}) {
  const id = `filter-${props.label.replace(/\s+/g, '-').toLowerCase()}`
  return (
    <>
      <label htmlFor={id} className="sr-only">
        {props.label}
      </label>
      <select
        id={id}
        className={`${selectClass} ${props.value != null ? 'border-ocean-700 bg-ocean-100 text-ocean-800' : ''}`}
        value={props.value ?? ''}
        onChange={(e) => props.onChange(e.target.value === '' ? null : Number(e.target.value))}
      >
        <option value="">{props.anyLabel}</option>
        {props.options.map((v) => (
          <option key={v} value={v}>
            {props.format(v)}
          </option>
        ))}
      </select>
    </>
  )
}

export function Header(props: Props) {
  const { filters, onFiltersChange } = props
  const { user, signOut } = useAuth()
  const set = (key: keyof ListingFilters) => (value: number | null) => onFiltersChange({ ...filters, [key]: value })

  return (
    <header className="flex flex-wrap items-center gap-x-5 gap-y-3 border-b border-slate-200 px-4 py-3 sm:px-6">
      <a href="/" className="order-1 flex items-center gap-2.5" aria-label="PropLens home">
        <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-ocean-700">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#fff" strokeWidth="2.4" strokeLinejoin="round" aria-hidden="true">
            <path d="M12 21s-7-6.2-7-11a7 7 0 0 1 14 0c0 4.8-7 11-7 11z" />
            <circle cx="12" cy="10" r="2.5" fill="#fb7185" stroke="none" />
          </svg>
        </span>
        <span className="font-display text-xl font-bold text-ocean-900">PropLens</span>
      </a>

      {/* Phones: one row you can swipe sideways under the logo. Desktop: inline, wrapping if needed. */}
      <div
        className="order-3 -mx-4 flex w-[calc(100%+2rem)] items-center gap-2 overflow-x-auto px-4 pb-1 *:shrink-0 lg:order-2 lg:mx-0 lg:w-auto lg:flex-1 lg:flex-wrap lg:overflow-visible lg:px-0 lg:pb-0"
        role="group"
        aria-label="Filters"
      >
        <NumberSelect label="Minimum price" value={filters.min_price} options={PRICE_OPTIONS} format={(v) => `Min ${priceLabel(v)}`} anyLabel="Min price" onChange={set('min_price')} />
        <NumberSelect label="Maximum price" value={filters.max_price} options={PRICE_OPTIONS} format={(v) => `Max ${priceLabel(v)}`} anyLabel="Max price" onChange={set('max_price')} />
        <NumberSelect label="Bedrooms" value={filters.min_beds} options={[1, 2, 3, 4, 5]} format={(v) => `${v}+ beds`} anyLabel="Any beds" onChange={set('min_beds')} />
        <NumberSelect label="Bathrooms" value={filters.min_baths} options={[1, 2, 3]} format={(v) => `${v}+ baths`} anyLabel="Any baths" onChange={set('min_baths')} />
        <label htmlFor="sort" className="sr-only">
          Sort
        </label>
        <select id="sort" className={selectClass} value={props.sort} onChange={(e) => props.onSortChange(e.target.value as SortOrder)}>
          <option value="price_asc">Price: low to high</option>
          <option value="price_desc">Price: high to low</option>
          <option value="newest">Newest listings</option>
        </select>
      </div>

      <div className="order-2 ml-auto flex items-center gap-2 lg:order-3 lg:ml-0">
        <button type="button" onClick={props.onOpenSaved} className="h-10 rounded-full border border-slate-300 px-4 text-sm font-semibold text-slate-800 hover:border-ocean-700">
          <span className="sm:hidden">Saved</span>
          <span className="hidden sm:inline">Saved searches</span>
        </button>
        <button type="button" onClick={props.onSaveSearch} className="h-10 rounded-full bg-coral-400 px-4 text-sm font-bold text-slate-950 hover:bg-coral-400/90">
          <span className="sm:hidden">Save</span>
          <span className="hidden sm:inline">Save search</span>
        </button>
        {user ? (
          <button type="button" onClick={signOut} className="h-10 rounded-full px-3 text-sm font-semibold text-slate-600 hover:bg-slate-100" title={user.email}>
            Sign out
          </button>
        ) : (
          <button type="button" onClick={props.onSignIn} className="h-10 rounded-full px-3 text-sm font-semibold text-ocean-700 hover:bg-ocean-50">
            Sign in
          </button>
        )}
      </div>
    </header>
  )
}
