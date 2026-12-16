import { useQuery } from '@tanstack/react-query'
import { api } from '../lib/api'
import { formatUsd } from '../lib/finance'
import type { Listing } from '../lib/types'
import { Calculator } from './Calculator'

function Comps({ listing }: { listing: Listing }) {
  const comps = useQuery({ queryKey: ['comps', listing.id], queryFn: () => api.comps(listing.id), staleTime: Infinity })

  if (comps.isPending) return <div className="h-24 animate-pulse rounded-xl bg-slate-100" aria-label="Loading nearby sales" />
  if (comps.isError) return <p className="text-sm text-coral-800">Couldn&apos;t load nearby sales: {comps.error.message}</p>

  const c = comps.data
  return (
    <section aria-label="Nearby sales" className="flex flex-col gap-2.5">
      <div className="rounded-xl border border-slate-200 p-3">
        <p className="font-semibold text-slate-900">{c.label}</p>
        {c.median_price_per_sqft != null && (
          <p className="mt-0.5 text-[13px] text-slate-600">
            This home: ${Math.round(c.listing_price_per_sqft)}/sq ft · Nearby median: ${Math.round(c.median_price_per_sqft)}/sq ft ·{' '}
            {c.comps.length} sales within {(c.radius_m / 1609).toFixed(1)} mi in {c.months} months
          </p>
        )}
      </div>
      {c.comps.length > 0 && (
        <details className="rounded-xl border border-slate-200 p-3">
          <summary className="cursor-pointer text-sm font-semibold text-slate-800">See the {c.comps.length} nearby sales</summary>
          <table className="mt-2 w-full text-left text-[13px]">
            <thead className="text-slate-500">
              <tr>
                <th className="py-1 font-medium">Address</th>
                <th className="py-1 text-right font-medium">Price</th>
                <th className="py-1 text-right font-medium">$/sq ft</th>
              </tr>
            </thead>
            <tbody>
              {c.comps.map((s) => (
                <tr key={s.id} className="border-t border-slate-100">
                  <td className="py-1.5 pr-2">
                    {s.address}
                    <span className="block text-xs text-slate-500">
                      {s.sold_on} · {(s.distance_m / 1609).toFixed(2)} mi
                    </span>
                  </td>
                  <td className="py-1.5 text-right">{formatUsd(s.price)}</td>
                  <td className="py-1.5 text-right">${Math.round(s.price_per_sqft)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </details>
      )}
    </section>
  )
}

export function DetailPanel({ listing, onClose }: { listing: Listing | null; onClose: () => void }) {
  if (!listing) {
    return (
      <div className="flex h-full flex-col items-center justify-center gap-2 p-6 text-center">
        <svg width="44" height="44" viewBox="0 0 24 24" fill="none" stroke="#0369a1" strokeWidth="1.8" strokeLinejoin="round" aria-hidden="true">
          <path d="M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z" />
        </svg>
        <p className="font-display text-lg font-bold text-slate-800">Pick a home</p>
        <p className="text-sm text-slate-600">Select a home in the list or on the map to compare it with nearby sales and run the numbers.</p>
      </div>
    )
  }

  return (
    <div className="flex flex-col gap-4 p-5">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-sm text-slate-500">
            {listing.neighborhood} · Built {listing.year_built}
          </p>
          <h2 className="font-display text-xl font-bold text-slate-900">{listing.address}</h2>
          <p className="text-sm text-slate-700">
            {formatUsd(listing.price)} · {listing.beds} bd · {listing.baths} ba · {listing.sqft.toLocaleString()} sq ft
          </p>
        </div>
        <button type="button" onClick={onClose} aria-label="Close details" className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg text-slate-500 hover:bg-slate-100">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" aria-hidden="true">
            <path d="M6 6l12 12M18 6L6 18" />
          </svg>
        </button>
      </div>
      <Comps listing={listing} />
      <Calculator listing={listing} />
    </div>
  )
}
