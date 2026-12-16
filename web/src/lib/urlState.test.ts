import { describe, expect, it } from 'vitest'
import { polygonFromPoints, rectangle } from './geo'
import { decodeSearch, encodeSearch } from './urlState'

describe('URL search state', () => {
  it('round-trips an area, filters and sort', () => {
    const state = {
      area: rectangle(-97.76, 30.25, -97.72, 30.285),
      filters: { min_beds: 3, max_price: 600000 },
      sort: 'newest' as const,
    }
    const url = encodeSearch(state)
    expect(url).toContain('minBeds=3')
    expect(url).toContain('maxPrice=600000')
    expect(url).toContain('sort=newest')
    expect(decodeSearch(url)).toEqual(state)
  })

  it('leaves out defaults so URLs stay short', () => {
    expect(encodeSearch({ area: null, filters: {}, sort: 'price_asc' })).toBe('')
  })

  it('ignores malformed values instead of failing', () => {
    const state = decodeSearch('?area=abc;1,2&minBeds=-1&maxPrice=lots&sort=weird')
    expect(state).toEqual({ area: null, filters: {}, sort: 'price_asc' })
  })

  it('rejects out-of-range coordinates', () => {
    expect(decodeSearch('?area=-200,30;-97,30;-97,31').area).toBeNull()
  })
})

describe('polygonFromPoints', () => {
  it('closes the ring and needs at least 3 points', () => {
    expect(polygonFromPoints([[0, 0], [1, 0]])).toBeNull()
    const poly = polygonFromPoints([[0, 0], [1, 0], [1, 1]])
    expect(poly?.coordinates[0]).toEqual([[0, 0], [1, 0], [1, 1], [0, 0]])
  })
})
