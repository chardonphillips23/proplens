// Deal Scout: the AI agent's ranked picks for one saved search, and a button to run it now.
import { useMutation, useQuery } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { formatUsd } from '../lib/finance'
import type { DealMemo } from '../lib/types'

const POLL_MS = 4000
const POLL_GIVE_UP_MS = 150_000

function scoreClass(score: number): string {
  if (score >= 70) return 'bg-emerald-100 text-emerald-800'
  if (score >= 40) return 'bg-amber-100 text-amber-800'
  return 'bg-slate-100 text-slate-700'
}

function MemoView({ memo }: { memo: DealMemo }) {
  const when = new Date(memo.created_at).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
  return (
    <div className="flex flex-col gap-3">
      <p className="text-[12px] text-slate-500">
        {memo.trigger === 'manual' ? 'Run by you' : 'Daily run'} · {when} · {memo.model} · {memo.steps} steps
      </p>
      <p className="text-sm text-slate-700">{memo.summary}</p>
      {memo.status === 'completed' ? (
        <ol className="flex flex-col gap-2">
          {memo.picks.map((p) => (
            <li key={p.listing_id} className="rounded-xl border border-slate-200 p-3">
              <div className="flex items-start justify-between gap-3">
                <p className="font-semibold text-slate-900">
                  {p.rank}. {p.address} · {formatUsd(p.price)}
                </p>
                <span className={`shrink-0 rounded-full px-2 py-0.5 text-[12px] font-bold ${scoreClass(p.score)}`}>{p.score}/100</span>
              </div>
              <p className="mt-1 text-sm text-slate-700">{p.headline}</p>
              {p.reasons.length > 0 && (
                <ul className="mt-1.5 text-[13px] text-emerald-800">
                  {p.reasons.map((r) => (
                    <li key={r}>+ {r}</li>
                  ))}
                </ul>
              )}
              {p.risks.length > 0 && (
                <ul className="mt-1 text-[13px] text-coral-800">
                  {p.risks.map((r) => (
                    <li key={r}>! {r}</li>
                  ))}
                </ul>
              )}
            </li>
          ))}
        </ol>
      ) : (
        <p role="alert" className="rounded-lg bg-coral-100 px-3 py-2 text-sm text-coral-800">
          This run didn&apos;t finish. Try again later.
        </p>
      )}
      <p className="text-[12px] text-slate-500">AI analysis of sample data. Estimates, not financial advice.</p>
    </div>
  )
}

export function DealScoutPanel({ savedSearchId }: { savedSearchId: number }) {
  // While a run is in progress, remember the newest memo id we had and when we started waiting.
  const [waiting, setWaiting] = useState<{ since: number; afterId: number } | null>(null)

  const memos = useQuery({
    queryKey: ['dealMemos', savedSearchId],
    queryFn: () => api.dealMemos(savedSearchId),
    refetchInterval: (query) => {
      if (!waiting) return false
      const newest = query.state.data?.[0]?.id ?? 0
      if (newest > waiting.afterId || Date.now() - waiting.since > POLL_GIVE_UP_MS) return false
      return POLL_MS
    },
  })

  const latest = memos.data?.[0]
  const running = waiting !== null && (latest?.id ?? 0) <= waiting.afterId

  // Stop showing "Working…" if no memo arrives in time (the run failed to start, or is very slow).
  useEffect(() => {
    if (!waiting) return
    const timer = setTimeout(() => setWaiting(null), POLL_GIVE_UP_MS)
    return () => clearTimeout(timer)
  }, [waiting])

  const start = useMutation({
    mutationFn: () => api.startDealScout(savedSearchId),
    onSuccess: () => setWaiting({ since: Date.now(), afterId: latest?.id ?? 0 }),
  })

  return (
    <section aria-label="Deal Scout" className="mt-2 rounded-xl bg-ocean-50 p-3">
      <div className="mb-2 flex items-center justify-between gap-3">
        <div>
          <p className="font-semibold text-slate-900">Deal Scout</p>
          <p className="text-[13px] text-slate-600">An AI agent checks this area&apos;s homes against nearby sales and rental returns, and ranks the best deals.</p>
        </div>
        <button
          type="button"
          onClick={() => start.mutate()}
          disabled={start.isPending || running}
          className="h-9 shrink-0 rounded-lg bg-coral-400 px-3 text-sm font-bold text-slate-950 disabled:opacity-60"
        >
          {running ? 'Working…' : 'Run now'}
        </button>
      </div>
      {start.isError && (
        <p role="alert" className="mb-2 rounded-lg bg-coral-100 px-3 py-2 text-sm text-coral-800">
          {start.error.message}
        </p>
      )}
      {running && (
        <p role="status" className="mb-2 text-sm text-slate-700">
          Searching the area, checking comps and running the numbers. This takes up to a minute…
        </p>
      )}
      {memos.isPending && <div className="h-16 animate-pulse rounded-lg bg-white/60" aria-label="Loading Deal Scout memos" />}
      {memos.isError && <p className="text-sm text-coral-800">{memos.error.message}</p>}
      {memos.data && !latest && !running && <p className="text-sm text-slate-600">No memo yet. It runs daily, or click &ldquo;Run now&rdquo;.</p>}
      {latest && !running && <MemoView memo={latest} />}
    </section>
  )
}
