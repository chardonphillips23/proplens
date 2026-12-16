import { describe, expect, it } from 'vitest'
import { DEFAULT_ASSUMPTIONS, analyze, formatShortUsd, formatSignedUsd, formatUsd, monthlyPayment } from './finance'

describe('monthlyPayment', () => {
  it('matches standard mortgage tables', () => {
    expect(monthlyPayment(100_000, 6, 30)).toBeCloseTo(599.55, 2)
    expect(monthlyPayment(200_000, 5, 15)).toBeCloseTo(1581.59, 2)
  })

  it('handles a 0% rate as simple division', () => {
    expect(monthlyPayment(120_000, 0, 10)).toBe(1000)
  })

  it('is zero with nothing borrowed', () => {
    expect(monthlyPayment(0, 6.5, 30)).toBe(0)
  })
})

describe('analyze', () => {
  // $400k home, $2,600 rent, default assumptions (20% down, 6.5%, 30 years, 1.8% tax, $2,400 insurance, 5% + 5%)
  const result = analyze(400_000, 2600, DEFAULT_ASSUMPTIONS)

  it('splits the price into down payment and loan', () => {
    expect(result.downPayment).toBe(80_000)
    expect(result.loanAmount).toBe(320_000)
  })

  it('computes the monthly costs', () => {
    expect(result.principalAndInterest).toBeCloseTo(2022.62, 2)
    expect(result.propertyTax).toBeCloseTo(600, 2)
    expect(result.insurance).toBe(200)
    expect(result.totalPayment).toBeCloseTo(2822.62, 2)
  })

  it('computes cash flow, cap rate and cash-on-cash return', () => {
    expect(result.cashFlow).toBeCloseTo(-482.62, 2)
    expect(result.netOperatingIncomeAnnual).toBeCloseTo(18_480, 2)
    expect(result.capRatePct).toBeCloseTo(4.62, 2)
    expect(result.cashOnCashPct).toBeCloseTo(-7.239, 2)
  })

  it('reaches positive cash flow with a bigger down payment', () => {
    const allCash = analyze(400_000, 2600, { ...DEFAULT_ASSUMPTIONS, downPaymentPct: 100 })
    expect(allCash.principalAndInterest).toBe(0)
    expect(allCash.cashFlow).toBeGreaterThan(0)
  })
})

describe('formatting', () => {
  it('formats dollars', () => {
    expect(formatUsd(389000)).toBe('$389,000')
    expect(formatShortUsd(389000)).toBe('$389k')
    expect(formatShortUsd(1_250_000)).toBe('$1.3M')
    expect(formatSignedUsd(310.4)).toBe('+$310')
    expect(formatSignedUsd(-482.6)).toBe('−$483')
  })
})
