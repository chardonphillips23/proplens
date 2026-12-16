// Investment math for the calculator. Pure functions, unit-tested in finance.test.ts.
// Every assumption is visible and editable in the UI, because these are estimates, not advice.

export interface Assumptions {
  downPaymentPct: number // % of price paid up front
  interestRatePct: number // annual mortgage rate
  termYears: number
  propertyTaxPct: number // annual tax as % of price
  insuranceAnnual: number // dollars per year
  maintenancePct: number // % of rent set aside for repairs
  vacancyPct: number // % of the year expected empty
}

export const DEFAULT_ASSUMPTIONS: Assumptions = {
  downPaymentPct: 20,
  interestRatePct: 6.5,
  termYears: 30,
  propertyTaxPct: 1.8,
  insuranceAnnual: 2400,
  maintenancePct: 5,
  vacancyPct: 5,
}

/** Standard fixed-rate mortgage payment (principal + interest) per month. */
export function monthlyPayment(principal: number, annualRatePct: number, years: number): number {
  const n = years * 12
  if (principal <= 0 || n <= 0) return 0
  const r = annualRatePct / 100 / 12
  if (r === 0) return principal / n
  return (principal * r) / (1 - Math.pow(1 + r, -n))
}

export interface Analysis {
  downPayment: number
  loanAmount: number
  principalAndInterest: number
  propertyTax: number // monthly
  insurance: number // monthly
  totalPayment: number // monthly: mortgage + tax + insurance
  maintenance: number // monthly
  vacancy: number // monthly
  cashFlow: number // monthly, after every cost
  netOperatingIncomeAnnual: number // rent minus operating costs, before the mortgage
  capRatePct: number // NOI / price
  cashOnCashPct: number // yearly cash flow / cash put in
}

export function analyze(price: number, monthlyRent: number, a: Assumptions): Analysis {
  const downPayment = (price * a.downPaymentPct) / 100
  const loanAmount = price - downPayment
  const principalAndInterest = monthlyPayment(loanAmount, a.interestRatePct, a.termYears)
  const propertyTax = (price * a.propertyTaxPct) / 100 / 12
  const insurance = a.insuranceAnnual / 12
  const maintenance = (monthlyRent * a.maintenancePct) / 100
  const vacancy = (monthlyRent * a.vacancyPct) / 100

  const totalPayment = principalAndInterest + propertyTax + insurance
  const cashFlow = monthlyRent - totalPayment - maintenance - vacancy
  // NOI excludes the mortgage: it measures the property, not how it's financed.
  const netOperatingIncomeAnnual = (monthlyRent - propertyTax - insurance - maintenance - vacancy) * 12

  return {
    downPayment,
    loanAmount,
    principalAndInterest,
    propertyTax,
    insurance,
    totalPayment,
    maintenance,
    vacancy,
    cashFlow,
    netOperatingIncomeAnnual,
    capRatePct: price > 0 ? (netOperatingIncomeAnnual / price) * 100 : 0,
    cashOnCashPct: downPayment > 0 ? ((cashFlow * 12) / downPayment) * 100 : 0,
  }
}

const usd0 = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 })

export function formatUsd(value: number): string {
  return usd0.format(Math.round(value))
}

/** "$389k", "$1.2M" for map pins. */
export function formatShortUsd(value: number): string {
  if (value >= 1_000_000) return `$${(value / 1_000_000).toFixed(value >= 10_000_000 ? 0 : 1)}M`
  return `$${Math.round(value / 1000)}k`
}

export function formatSignedUsd(value: number): string {
  const rounded = Math.round(value)
  return `${rounded >= 0 ? '+' : '−'}${usd0.format(Math.abs(rounded))}`
}
