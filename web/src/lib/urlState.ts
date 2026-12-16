// Keeps the search in the URL, so a search can be bookmarked or shared and survives a refresh.
// Example: ?area=-97.76,30.25;-97.72,30.25;-97.72,30.285&minBeds=3&sort=newest

import { polygonFromPoints } from './geo'
import type { GeoJSONPolygon, ListingFilters, LngLat, SortOrder } from './types'

export interface SearchState {
  area: GeoJSONPolygon | null
  filters: ListingFilters
  sort: SortOrder
}

const FILTER_PARAMS: [keyof ListingFilters, string][] = [
  ['min_price', 'minPrice'],
  ['max_price', 'maxPrice'],
  ['min_beds', 'minBeds'],
  ['min_baths', 'minBaths'],
  ['min_sqft', 'minSqft'],
]
const SORTS: SortOrder[] = ['price_asc', 'price_desc', 'newest']

export function encodeSearch(state: SearchState): string {
  const params = new URLSearchParams()
  if (state.area) {
    const ring = state.area.coordinates[0].slice(0, -1) // the closing point is implied
    params.set('area', ring.map(([lng, lat]) => `${lng},${lat}`).join(';'))
  }
  for (const [key, param] of FILTER_PARAMS) {
    const value = state.filters[key]
    if (value != null) params.set(param, String(value))
  }
  if (state.sort !== 'price_asc') params.set('sort', state.sort)
  const query = params.toString()
  return query ? `?${query}` : ''
}

/** Read the URL defensively: anything malformed is ignored rather than breaking the page. */
export function decodeSearch(search: string): SearchState {
  const params = new URLSearchParams(search)

  let area: GeoJSONPolygon | null = null
  const rawArea = params.get('area')
  if (rawArea) {
    const points = rawArea.split(';').map((pair) => pair.split(',').map(Number) as LngLat)
    const valid = points.every(
      (p) => p.length === 2 && Math.abs(p[0]) <= 180 && Math.abs(p[1]) <= 90 && p.every(Number.isFinite),
    )
    if (valid && points.length <= 500) area = polygonFromPoints(points)
  }

  const filters: ListingFilters = {}
  for (const [key, param] of FILTER_PARAMS) {
    const raw = params.get(param)
    if (raw === null) continue
    const value = Number(raw)
    if (Number.isFinite(value) && value >= 0) filters[key] = value
  }

  const rawSort = params.get('sort') as SortOrder | null
  const sort = rawSort && SORTS.includes(rawSort) ? rawSort : 'price_asc'

  return { area, filters, sort }
}
