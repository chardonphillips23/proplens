// Mirrors the API's response models (api/app/schemas.py).

export type LngLat = [number, number]

export interface GeoJSONPolygon {
  type: 'Polygon'
  coordinates: LngLat[][]
}

export interface ListingFilters {
  min_price?: number | null
  max_price?: number | null
  min_beds?: number | null
  min_baths?: number | null
  min_sqft?: number | null
}

export type SortOrder = 'price_asc' | 'price_desc' | 'newest'

export interface SearchRequest {
  area: GeoJSONPolygon
  filters: ListingFilters
  sort: SortOrder
  page: number
  page_size: number
}

export interface Listing {
  id: number
  address: string
  city: string
  neighborhood: string
  latitude: number
  longitude: number
  price: number
  beds: number
  baths: number
  sqft: number
  year_built: number
  est_rent: number
  price_per_sqft: number
  listed_at: string
}

export interface SearchResponse {
  items: Listing[]
  total: number
  page: number
  page_size: number
}

export interface CompSale {
  id: number
  address: string
  price: number
  sqft: number
  beds: number
  price_per_sqft: number
  sold_on: string
  distance_m: number
}

export interface CompsResponse {
  listing_id: number
  radius_m: number
  months: number
  comps: CompSale[]
  listing_price_per_sqft: number
  median_price_per_sqft: number | null
  difference_pct: number | null
  label: string
}

export interface TokenResponse {
  access_token: string
  token_type: 'bearer'
  expires_in: number
}

export interface User {
  id: number
  email: string
  created_at: string
}

export interface SavedSearch {
  id: number
  name: string
  area: GeoJSONPolygon
  filters: ListingFilters
  created_at: string
  last_checked_at: string
}

// ---------- Deal Scout (AI agent) ----------

export interface DealPick {
  listing_id: number
  rank: number
  score: number
  headline: string
  reasons: string[]
  risks: string[]
  address: string
  price: number
}

export interface DealMemo {
  id: number
  saved_search_id: number
  created_at: string
  trigger: 'schedule' | 'manual'
  status: 'completed' | 'failed'
  model: string
  summary: string
  picks: DealPick[]
  steps: number
  input_tokens: number
  output_tokens: number
}
