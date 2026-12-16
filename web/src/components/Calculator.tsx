import { useId, useState } from 'react'
import { DEFAULT_ASSUMPTIONS, analyze, formatSignedUsd, formatUsd, type Assumptions } from '../lib/finance'
import type { Listing } from '../lib/types'

function Slider(props: {
  label: string
  display: string
  value: number
  min: number
  max: number
  step: number
  accent: string
  onChange: (value: number) => void
}) {
  const id = useId()
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="flex justify-between text-sm font-semibold text-slate-800">
        <span>{props.label}</span>
        <span>{props.display}</span>
      </label>
      <input
        id={id}
        type="range"
        min={props.min}
        max={props.max}
        step={props.step}
        value={props.value}
        onChange={(e) => props.onChange(Number(e.target.value))}
        className="w-full"
        style={{ accentColor: props.accent }}
      />
    </div>
  )
}

function NumberField(props: { label: string; value: number; step: number; suffix: string; onChange: (v: number) => void }) {
  const id = useId()
  return (
    <div className="flex items-center justify-between gap-3">
      <label htmlFor={id} className="text-sm text-slate-700">
        {props.label}
      </label>
      <div className="flex items-center gap-1">
        <input
          id={id}
          type="number"
          min={0}
          step={props.step}
          value={props.value}
          onChange={(e) => props.onChange(Math.max(0, Number(e.target.value) || 0))}
          className="h-8 w-24 rounded-md border border-slate-300 px-2 text-right text-sm"
        />
        <span className="w-10 text-xs text-slate-500">{props.suffix}</span>
      </div>
    </div>
  )
}

export function Calculator({ listing }: { listing: Listing }) {
  const [a, setA] = useState<Assumptions>(DEFAULT_ASSUMPTIONS)
  // A rent the user typed applies only to the home it was typed for; other homes start from their own estimate.
  const [rentOverride, setRentOverride] = useState<{ id: number; rent: number } | null>(null)
  const rent = rentOverride?.id === listing.id ? rentOverride.rent : listing.est_rent
  const setRent = (value: number) => setRentOverride({ id: listing.id, rent: value })

  const r = analyze(listing.price, rent, a)
  const update = (key: keyof Assumptions) => (value: number) => setA((prev) => ({ ...prev, [key]: value }))

  return (
    <section aria-label="Investment calculator" className="flex flex-col gap-4">
      <div className="rounded-2xl bg-ocean-900 p-4 text-white">
        <p className="text-sm text-ocean-200">Estimated monthly payment</p>
        <p className="font-display text-4xl font-bold">{formatUsd(r.totalPayment)}</p>
        <p className="text-[13px] text-ocean-200">
          {formatUsd(r.principalAndInterest)} mortgage · {formatUsd(r.propertyTax)} tax · {formatUsd(r.insurance)} insurance
        </p>
      </div>

      <Slider
        label="Down payment"
        display={`${a.downPaymentPct}% · ${formatUsd(r.downPayment)}`}
        value={a.downPaymentPct}
        min={0}
        max={100}
        step={1}
        accent="#0369a1"
        onChange={update('downPaymentPct')}
      />
      <Slider
        label="Interest rate"
        display={`${a.interestRatePct.toFixed(2)}%`}
        value={a.interestRatePct}
        min={2}
        max={10}
        step={0.05}
        accent="#fb7185"
        onChange={update('interestRatePct')}
      />
      <Slider
        label="Expected rent"
        display={`${formatUsd(rent)}/mo`}
        value={rent}
        min={500}
        max={Math.max(8000, listing.est_rent * 2)}
        step={10}
        accent="#0369a1"
        onChange={setRent}
      />

      <div className="grid grid-cols-2 gap-2.5">
        <div className={`rounded-xl p-3 ${r.cashFlow >= 0 ? 'bg-emerald-50 text-emerald-800' : 'bg-coral-100 text-coral-800'}`}>
          <p className="text-[13px]">Cash flow</p>
          <p className="font-display text-xl font-bold">{formatSignedUsd(r.cashFlow)}/mo</p>
        </div>
        <div className="rounded-xl bg-ocean-50 p-3 text-ocean-900">
          <p className="text-[13px]">Cap rate</p>
          <p className="font-display text-xl font-bold">{r.capRatePct.toFixed(1)}%</p>
        </div>
        <div className="col-span-2 rounded-xl bg-slate-50 p-3 text-slate-800">
          <p className="text-[13px]">Cash-on-cash return (yearly cash flow ÷ down payment)</p>
          <p className="font-display text-xl font-bold">{a.downPaymentPct > 0 ? `${r.cashOnCashPct.toFixed(1)}%` : 'n/a with 0% down'}</p>
        </div>
      </div>

      <details className="rounded-xl border border-slate-200 p-3">
        <summary className="cursor-pointer text-sm font-semibold text-slate-800">Assumptions</summary>
        <div className="mt-3 flex flex-col gap-2">
          <NumberField label="Loan term" value={a.termYears} step={5} suffix="years" onChange={update('termYears')} />
          <NumberField label="Property tax" value={a.propertyTaxPct} step={0.1} suffix="%/yr" onChange={update('propertyTaxPct')} />
          <NumberField label="Insurance" value={a.insuranceAnnual} step={100} suffix="$/yr" onChange={update('insuranceAnnual')} />
          <NumberField label="Maintenance" value={a.maintenancePct} step={1} suffix="% rent" onChange={update('maintenancePct')} />
          <NumberField label="Vacancy" value={a.vacancyPct} step={1} suffix="% rent" onChange={update('vacancyPct')} />
          <button type="button" onClick={() => setA(DEFAULT_ASSUMPTIONS)} className="mt-1 self-start text-sm font-semibold text-ocean-700 hover:underline">
            Reset to defaults
          </button>
        </div>
      </details>

      <p className="text-xs leading-relaxed text-slate-500">
        Estimates from sample data and the assumptions above, not financial advice. Check current rates, taxes and insurance quotes before
        buying.
      </p>
    </section>
  )
}
