import { useQuery } from '@tanstack/react-query'
import { api } from '../lib/api'
import { formatUsd } from '../lib/finance'
import type { Listing } from '../lib/types'

const TINTS = [
  ['#7dd3fc', '#0369a1'],
  ['#fda4af', '#be185d'],
  ['#a5b4fc', '#4338ca'],
  ['#86efac', '#15803d'],
  ['#fcd34d', '#b45309'],
]

/** A simple drawn house, tinted per listing, so the list looks finished without real photos. */
function HouseThumb({ id }: { id: number }) {
  const [bg, door] = TINTS[id % TINTS.length]
  return (
    <div className="flex h-[88px] w-[112px] shrink-0 items-end justify-center overflow-hidden rounded-xl" style={{ background: bg }} aria-hidden="true">
      <svg width="80" height="64" viewBox="0 0 80 64">
        <path d="M8 34 L40 10 L72 34 V64 H8 Z" fill="#fff" opacity="0.92" />
        <rect x="33" y="42" width="14" height="22" fill={door} />
        <rect x="16" y="38" width="12" height="10" fill="#bae6fd" />
        <rect x="52" y="38" width="12" height="10" fill="#bae6fd" />
      </svg>
    </div>
  )
}

export function CompsLabel({ listingId }: { listingId: number }) {
  const comps = useQuery({ queryKey: ['comps', listingId], queryFn: () => api.comps(listingId), staleTime: Infinity })
  if (comps.isPending) return <span className="inline-block h-4 w-40 animate-pulse rounded bg-slate-200" aria-label="Loading comparison" />
  if (comps.isError) return null
  const diff = comps.data.difference_pct
  const color = diff == null || Math.abs(diff) <= 2 ? 'text-slate-600' : diff < 0 ? 'text-emerald-700' : 'text-amber-700'
  return <span className={`text-[13px] font-semibold ${color}`}>{comps.data.label}</span>
}

interface Props {
  listing: Listing
  selected: boolean
  hovered: boolean
  onSelect: (id: number) => void
  onHover: (id: number | null) => void
}

export function ListingCard({ listing, selected, hovered, onSelect, onHover }: Props) {
  return (
    <button
      type="button"
      aria-pressed={selected}
      onClick={() => onSelect(listing.id)}
      onMouseEnter={() => onHover(listing.id)}
      onMouseLeave={() => onHover(null)}
      onFocus={() => onHover(listing.id)}
      onBlur={() => onHover(null)}
      className={`flex w-full gap-3.5 rounded-2xl border p-3 text-left transition-colors ${
        selected ? 'border-2 border-ocean-700 bg-ocean-50' : hovered ? 'border-ocean-200 bg-ocean-50/60' : 'border-slate-200 bg-white hover:border-ocean-200'
      }`}
    >
      <HouseThumb id={listing.id} />
      <div className="flex min-w-0 flex-1 flex-col gap-0.5">
        <span className="font-display text-xl font-bold text-slate-900">{formatUsd(listing.price)}</span>
        <span className="text-sm text-slate-700">
          {listing.beds} bd · {listing.baths} ba · {listing.sqft.toLocaleString()} sq ft
        </span>
        <span className="truncate text-[13px] text-slate-500">
          {listing.address} · {listing.neighborhood}
        </span>
        <CompsLabel listingId={listing.id} />
      </div>
    </button>
  )
}
