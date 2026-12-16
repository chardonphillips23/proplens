import type { GeoJSONPolygon, LngLat } from './types'

/** Central Austin: the area searched on first visit. */
export const DEFAULT_AREA: GeoJSONPolygon = rectangle(-97.79, 30.235, -97.69, 30.32)

export const AUSTIN_CENTER: LngLat = [-97.74, 30.28]

export function rectangle(west: number, south: number, east: number, north: number): GeoJSONPolygon {
  return {
    type: 'Polygon',
    coordinates: [[
      [west, south],
      [east, south],
      [east, north],
      [west, north],
      [west, south],
    ]],
  }
}

/** Turn the points someone clicked into a valid GeoJSON polygon (ring closed, rounded). */
export function polygonFromPoints(points: LngLat[]): GeoJSONPolygon | null {
  if (points.length < 3) return null
  const ring = points.map(([lng, lat]) => [round(lng), round(lat)] as LngLat)
  const [first] = ring
  const last = ring[ring.length - 1]
  if (first[0] !== last[0] || first[1] !== last[1]) ring.push([first[0], first[1]])
  return { type: 'Polygon', coordinates: [ring] }
}

/** [[west, south], [east, north]] of a polygon, for fitting the map to it. */
export function boundsOf(polygon: GeoJSONPolygon): [LngLat, LngLat] {
  const ring = polygon.coordinates[0]
  const lngs = ring.map((p) => p[0])
  const lats = ring.map((p) => p[1])
  return [
    [Math.min(...lngs), Math.min(...lats)],
    [Math.max(...lngs), Math.max(...lats)],
  ]
}

/** 5 decimal places is about 1 meter: plenty for a drawn area, and keeps URLs short. */
export function round(value: number): number {
  return Math.round(value * 1e5) / 1e5
}
