import { Map as MapLibreMap, Marker, NavigationControl, setWorkerUrl, type GeoJSONSource } from 'maplibre-gl'
// MapLibre draws the map in a background worker shipped as its own file. Bundling moves MapLibre's code,
// so its default "worker sits next to me" lookup fails; ?url makes Vite copy the worker into the build
// and gives us its final address.
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?url'
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { formatShortUsd, formatUsd } from '../lib/finance'
import { AUSTIN_CENTER, boundsOf, polygonFromPoints, rectangle } from '../lib/geo'
import type { GeoJSONPolygon, Listing, LngLat } from '../lib/types'

// Free OpenStreetMap-based tiles with no API key (openfreemap.org). Override with VITE_MAP_STYLE_URL.
const STYLE_URL = import.meta.env.VITE_MAP_STYLE_URL ?? 'https://tiles.openfreemap.org/styles/positron'
const CLOSE_SHAPE_PX = 14 // clicking this close to the first point closes the shape

setWorkerUrl(workerUrl)

interface Props {
  area: GeoJSONPolygon
  /** Changes whenever the map should zoom to the area (first load, saved search loaded). */
  fitToken: number
  listings: Listing[]
  selectedId: number | null
  hoveredId: number | null
  onSelect: (id: number) => void
  onHover: (id: number | null) => void
  onAreaChange: (area: GeoJSONPolygon) => void
}

const EMPTY = { type: 'FeatureCollection', features: [] } as const

export function MapView(props: Props) {
  const { area, fitToken, listings, selectedId, hoveredId, onAreaChange } = props
  const containerRef = useRef<HTMLDivElement>(null)
  const mapRef = useRef<MapLibreMap | null>(null)
  const markersRef = useRef(new Map<number, { marker: Marker; el: HTMLButtonElement }>())
  const [loaded, setLoaded] = useState(false)
  const [mapError, setMapError] = useState(false)
  const [drawing, setDrawing] = useState(false)
  const [draft, setDraftState] = useState<LngLat[]>([])
  // The click handler reads the latest points from a ref, so deciding "close the shape?" stays side-effect free.
  const draftRef = useRef<LngLat[]>([])
  const setDraft = useCallback((points: LngLat[]) => {
    draftRef.current = points
    setDraftState(points)
  }, [])

  // Keep the latest callbacks in a ref, so map event listeners (attached once) never call stale ones.
  const callbacks = useRef(props)
  useLayoutEffect(() => {
    callbacks.current = props
  })

  // ---- Create the map once ----
  useEffect(() => {
    if (!containerRef.current) return
    const map = new MapLibreMap({
      container: containerRef.current,
      style: STYLE_URL,
      center: AUSTIN_CENTER,
      zoom: 11,
      attributionControl: { compact: true },
    })
    map.addControl(new NavigationControl({ showCompass: false }), 'top-right')

    map.on('load', () => {
      map.addSource('area', { type: 'geojson', data: EMPTY })
      map.addLayer({ id: 'area-fill', type: 'fill', source: 'area', paint: { 'fill-color': '#fb7185', 'fill-opacity': 0.1 } })
      map.addLayer({
        id: 'area-line',
        type: 'line',
        source: 'area',
        paint: { 'line-color': '#fb7185', 'line-width': 2.5, 'line-dasharray': [2, 1.5] },
      })
      map.addSource('draft', { type: 'geojson', data: EMPTY })
      map.addLayer({
        id: 'draft-line',
        type: 'line',
        source: 'draft',
        filter: ['==', ['geometry-type'], 'LineString'],
        paint: { 'line-color': '#0369a1', 'line-width': 2.5 },
      })
      map.addLayer({
        id: 'draft-points',
        type: 'circle',
        source: 'draft',
        filter: ['==', ['geometry-type'], 'Point'],
        paint: { 'circle-radius': 5, 'circle-color': '#ffffff', 'circle-stroke-color': '#0369a1', 'circle-stroke-width': 2.5 },
      })
      setLoaded(true)
    })
    // An error before the style loads means no map at all (offline, tiles blocked).
    map.on('error', () => {
      if (!map.isStyleLoaded()) setMapError(true)
    })

    mapRef.current = map
    const markers = markersRef.current
    return () => {
      markers.clear()
      map.remove()
      mapRef.current = null
    }
  }, [])

  // ---- Show the search area ----
  useEffect(() => {
    const source = mapRef.current?.getSource('area') as GeoJSONSource | undefined
    if (loaded && source) source.setData({ type: 'Feature', geometry: area, properties: {} })
  }, [area, loaded])

  // ---- Zoom to the area when asked ----
  useEffect(() => {
    if (!loaded || !mapRef.current) return
    mapRef.current.fitBounds(boundsOf(area), { padding: 48, duration: 600 })
    // Only re-fit when fitToken changes, not on every area change (drawing shouldn't jump the map).
  }, [fitToken, loaded]) // eslint-disable-line react-hooks/exhaustive-deps

  // ---- Price pins ----
  useEffect(() => {
    const map = mapRef.current
    if (!map) return
    const markers = markersRef.current
    markers.forEach(({ marker }) => marker.remove())
    markers.clear()

    for (const listing of listings) {
      const el = document.createElement('button')
      el.type = 'button'
      el.className = 'price-pin'
      el.textContent = formatShortUsd(listing.price)
      el.setAttribute('aria-label', `${listing.address}, ${formatUsd(listing.price)}`)
      el.addEventListener('click', (e) => {
        e.stopPropagation() // don't also count as a map click while drawing
        callbacks.current.onSelect(listing.id)
      })
      el.addEventListener('mouseenter', () => callbacks.current.onHover(listing.id))
      el.addEventListener('mouseleave', () => callbacks.current.onHover(null))
      const marker = new Marker({ element: el }).setLngLat([listing.longitude, listing.latitude]).addTo(map)
      markers.set(listing.id, { marker, el })
    }
  }, [listings])

  // ---- Highlight the hovered and selected pins; bring the selected one into view ----
  useEffect(() => {
    markersRef.current.forEach(({ el }, id) => {
      el.classList.toggle('is-selected', id === selectedId)
      el.classList.toggle('is-hovered', id === hoveredId)
    })
  }, [selectedId, hoveredId, listings])

  useEffect(() => {
    const map = mapRef.current
    const listing = listings.find((l) => l.id === selectedId)
    if (!map || !listing) return
    const point: LngLat = [listing.longitude, listing.latitude]
    if (!map.getBounds().contains(point)) map.easeTo({ center: point, duration: 500 })
  }, [selectedId, listings])

  // ---- Drawing a custom area ----
  const finishDrawing = useCallback(
    (points: LngLat[]) => {
      const polygon = polygonFromPoints(points)
      if (polygon) onAreaChange(polygon)
      setDrawing(false)
      setDraft([])
    },
    [onAreaChange, setDraft],
  )

  const cancelDrawing = useCallback(() => {
    setDrawing(false)
    setDraft([])
  }, [setDraft])

  useEffect(() => {
    const map = mapRef.current
    if (!map || !drawing) return
    map.getCanvas().style.cursor = 'crosshair'
    map.doubleClickZoom.disable()

    const onClick = (e: { lngLat: { lng: number; lat: number }; point: { x: number; y: number } }) => {
      const points = draftRef.current
      if (points.length >= 3) {
        const first = map.project(points[0])
        if (Math.hypot(first.x - e.point.x, first.y - e.point.y) < CLOSE_SHAPE_PX) {
          finishDrawing(points)
          return
        }
      }
      setDraft([...points, [e.lngLat.lng, e.lngLat.lat]])
    }
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') cancelDrawing()
    }
    map.on('click', onClick)
    window.addEventListener('keydown', onKey)
    return () => {
      map.off('click', onClick)
      window.removeEventListener('keydown', onKey)
      map.getCanvas().style.cursor = ''
      map.doubleClickZoom.enable()
    }
  }, [drawing, finishDrawing, cancelDrawing, setDraft])

  useEffect(() => {
    const source = mapRef.current?.getSource('draft') as GeoJSONSource | undefined
    if (!loaded || !source) return
    source.setData({
      type: 'FeatureCollection',
      features: [
        ...(draft.length >= 2
          ? [{ type: 'Feature' as const, geometry: { type: 'LineString' as const, coordinates: draft }, properties: {} }]
          : []),
        ...draft.map((p) => ({ type: 'Feature' as const, geometry: { type: 'Point' as const, coordinates: p }, properties: {} })),
      ],
    })
  }, [draft, loaded])

  const searchThisView = () => {
    const b = mapRef.current?.getBounds()
    if (b) onAreaChange(rectangle(b.getWest(), b.getSouth(), b.getEast(), b.getNorth()))
  }

  return (
    <section aria-label="Map of search results" className="relative h-full min-h-[420px] w-full">
      <div ref={containerRef} className="absolute inset-0" />

      <div className="absolute left-3 top-3 z-10 flex max-w-[calc(100%-80px)] flex-wrap items-center gap-2">
        {drawing ? (
          <div className="flex flex-wrap items-center gap-2 rounded-xl bg-white p-2 pl-3 shadow-lg">
            <span className="text-sm text-slate-700" role="status">
              {draft.length < 3
                ? `Click the map to add points (${draft.length} of at least 3)`
                : 'Click the first point or press Finish to close the shape'}
            </span>
            <button
              type="button"
              onClick={() => finishDrawing(draft)}
              disabled={draft.length < 3}
              className="h-9 rounded-lg bg-ocean-700 px-3 text-sm font-semibold text-white disabled:cursor-not-allowed disabled:bg-slate-300"
            >
              Finish
            </button>
            <button type="button" onClick={cancelDrawing} className="h-9 rounded-lg border border-slate-300 px-3 text-sm font-semibold">
              Cancel
            </button>
          </div>
        ) : (
          <>
            <button
              type="button"
              onClick={() => setDrawing(true)}
              disabled={!loaded}
              className="h-10 rounded-xl bg-white px-4 text-sm font-semibold text-ocean-900 shadow-lg hover:bg-ocean-50 disabled:opacity-60"
            >
              Draw an area
            </button>
            <button
              type="button"
              onClick={searchThisView}
              disabled={!loaded}
              className="h-10 rounded-xl bg-white px-4 text-sm font-semibold text-ocean-900 shadow-lg hover:bg-ocean-50 disabled:opacity-60"
            >
              Search this map view
            </button>
          </>
        )}
      </div>

      {mapError && (
        <div className="absolute inset-0 z-20 flex items-center justify-center bg-ocean-50/95 p-6 text-center">
          <div>
            <p className="font-display text-lg font-bold text-ocean-900">The map couldn&apos;t load</p>
            <p className="mt-1 text-sm text-slate-600">Check your internet connection. Search results still work in the list.</p>
          </div>
        </div>
      )}
    </section>
  )
}
