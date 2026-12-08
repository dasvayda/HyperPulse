import Link from "next/link";
import type { PaperPortfolioSummary } from "@/types";
import { Badge } from "@/components/ui/Badge";
import { LocalDateTime } from "@/components/ui/LocalDateTime";

const usd = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });

function percent(value: number) {
  const digits = value !== 0 && Math.abs(value) < 0.01 ? 3 : 2;
  const rounded = Number(value.toFixed(digits));
  return `${rounded > 0 ? "+" : ""}${rounded.toFixed(digits)}%`;
}

function isEvaluationPaused(summary: PaperPortfolioSummary) {
  const checkAge = Date.now() - Date.parse(summary.evaluation_checked_at ?? "");
  return summary.evaluation_paused || !Number.isFinite(checkAge) || checkAge > 10 * 60 * 1000;
}

export function PaperPortfolioPreview({ summary, loading = false }: {
  summary: PaperPortfolioSummary | null;
  loading?: boolean;
}) {
  const recorded = Boolean(summary?.last_evaluated_at);
  return <section aria-labelledby="home-paper-portfolio" className="rounded-xl border border-border bg-bg-surface p-4 sm:p-5">
    <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
      <h2 id="home-paper-portfolio" className="text-base font-semibold text-text-primary">Paper Portfolio</h2>
      <Link href="/performance" className="text-xs text-accent hover:underline">Full performance →</Link>
    </div>
    <p className="mt-1 text-xs text-text-muted">Simulated strategy · Top 5 whale signals</p>
    {summary && recorded ? <>
      <p className="mt-3 text-xl font-semibold tabular-nums">{usd.format(summary.initial_cash)} → {usd.format(summary.nav)}</p>
      <p className={`mt-1 text-sm tabular-nums ${summary.return_pct < 0 ? "text-negative" : summary.return_pct > 0 ? "text-positive" : "text-text-muted"}`}>
        {percent(summary.return_pct)} net after costs
      </p>
      <p className="mt-2 text-xs text-text-muted">Last evaluation <LocalDateTime value={summary.last_evaluated_at} /></p>
      {isEvaluationPaused(summary) ? <p className="mt-1 text-xs text-text-muted">Paused · showing the last recorded results</p>
        : !summary.minimum_sample_met ? <p className="mt-1 text-xs text-text-muted">Limited sample · {summary.observed_hour_buckets} hourly evaluations</p> : null}
    </> : <p className="mt-3 text-sm text-text-muted" role={loading ? "status" : undefined}>
      {loading ? "Loading recorded performance…" : summary ? "Waiting for the first recorded evaluation." : "Recorded performance unavailable."}
    </p>}
  </section>;
}

export function PaperPortfolioStatus({ summary, scope }: { summary: PaperPortfolioSummary; scope: string }) {
  const waiting = isEvaluationPaused(summary);
  const pause = summary.pause_reason;
  const settlement = pause?.match(/^Waiting for ([A-Z]+) funding\/mark at (.+)$/);
  return <section className="mb-6 rounded-xl border border-border bg-bg-surface p-5" aria-label="Paper portfolio status">
    <div className="flex flex-wrap items-center gap-2">
      <Badge variant={waiting ? "hold" : "accent"}>
        {waiting ? "Paused" : summary.warming_up ? "Collecting sample" : "Running"}
      </Badge>
      <span className="text-xs text-text-muted">{scope}</span>
    </div>
    {waiting ? <p className="mt-2 text-sm text-negative">
      {settlement ? <>Waiting for {settlement[1]} funding or mark price at <LocalDateTime value={settlement[2]} />.</>
        : pause ?? "No recent evaluation check. Showing the last recorded results."}
    </p> : <p className="mt-2 text-sm text-text-muted">Evaluating new paper orders as inputs arrive.</p>}
    <p className="mt-2 text-xs text-text-muted">
      Last successful evaluation <LocalDateTime value={summary.last_evaluated_at} />
      {summary.evaluation_checked_at ? <> · Last checked <LocalDateTime value={summary.evaluation_checked_at} /></> : null}
    </p>
    <div className="mt-3 flex flex-wrap gap-4 text-xs text-accent">
      <Link href="#paper-decisions" className="hover:underline">Latest decisions →</Link>
      <Link href="#paper-equity" className="hover:underline">Equity curve →</Link>
    </div>
  </section>;
}

export function PaperPortfolioCard({ summary }: { summary: PaperPortfolioSummary }) {
  const costs = summary.cumulative_fees + summary.cumulative_slippage - summary.cumulative_funding;
  return <section className="rounded-xl border border-border bg-bg-surface p-5" aria-label="Paper portfolio results">
    <h2 className="text-sm font-semibold">Recorded performance</h2>
    <p className="mt-2 text-2xl font-semibold tabular-nums">{usd.format(summary.initial_cash)} → {usd.format(summary.nav)}</p>
    <p className={`mt-1 text-sm ${summary.return_pct < 0 ? "text-negative" : summary.return_pct > 0 ? "text-positive" : "text-text-muted"}`}>
      {percent(summary.return_pct)} net · <span className="text-text-muted"><LocalDateTime value={summary.last_evaluated_at} /></span>
    </p>
    <dl className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
      <Metric label="BTC hold" value={summary.benchmark_return_pct == null ? "Unavailable" : percent(summary.benchmark_return_pct)} />
      <Metric label="Max drawdown" value={percent(summary.max_drawdown_pct)} />
      <Metric label="Simulated fills" value={String(summary.trades_count)} />
      <Metric label="Net costs" value={usd.format(costs)} />
    </dl>
    <p className="mt-4 text-xs text-text-muted">
      {summary.observed_hour_buckets}/720 hourly evaluations · {summary.fully_closed_positions_count}/100 fully closed positions.
      {summary.minimum_sample_met ? " Minimum sample reached." : " Below the minimum validation sample."}
    </p>
  </section>;
}

function Metric({ label, value }: { label: string; value: string }) {
  return <div>
    <dt className="text-xs text-text-muted">{label}</dt>
    <dd className="mt-1 text-sm font-medium tabular-nums">{value}</dd>
  </div>;
}
