import Link from "next/link";
import type { CohortBiasResponse } from "@/types";
import { formatUsd } from "@/lib/api";

interface PositionMixProps {
  label: string;
  long: number;
  notional: number;
  wallets: number;
}

function PositionMix({ label, long, notional, wallets }: PositionMixProps) {
  const leading = long >= 50 ? long : 100 - long;
  const bias = long === 50 ? "50% long / 50% short" : `${Number(leading.toFixed(1))}% ${long > 50 ? "long" : "short"}`;
  return (
    <div className="space-y-1.5">
      <div className="flex flex-wrap items-baseline justify-between gap-x-2 gap-y-1 text-xs">
        <span className="text-text-muted">{label}</span>
        <span className="font-semibold tabular-nums text-text-primary">{bias}</span>
      </div>
      <div aria-hidden="true" className="h-2 overflow-hidden rounded-full bg-negative/65">
        <div className="h-full bg-positive/70" style={{ width: `${long}%` }} />
      </div>
      <p className="text-xs tabular-nums text-text-muted">
        {formatUsd(notional)} · {wallets} {wallets === 1 ? "wallet" : "wallets"}
      </p>
    </div>
  );
}

export function CohortBiasPanel({ data }: { data: CohortBiasResponse }) {
  const rows = data.assets.flatMap(row => {
    const smart = row.smart_long_pct;
    const rest = row.rest_long_pct;
    if (smart == null || rest == null) return [];
    return [{ row, smart, rest, gap: Math.abs(row.delta_pp ?? smart - rest) }];
  }).sort((a, b) => b.gap - a.gap).slice(0, 3);

  return (
    <section aria-labelledby="cohort-splits-title" className="rounded-xl border border-border bg-bg-surface p-5">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-2">
        <h2 id="cohort-splits-title" className="text-base font-semibold text-text-primary">Smart vs Rest</h2>
        <Link href="/insights#cohort-heatmap" className="text-xs text-accent hover:underline">View full heatmap →</Link>
      </div>
      <p className="mt-2 text-xs text-text-muted">
        Biggest positioning gaps among top-volume markets. Compares the {data.smart_n} largest tracked wallets by account value with the rest of the tracked sample. Bars show the <span className="text-positive">long</span> and <span className="text-negative">short</span> share of position value.
      </p>
      {rows.length ? (
        <ul className="mt-4 grid gap-3 [grid-template-columns:repeat(auto-fit,minmax(min(100%,13rem),1fr))]">
          {rows.map(({ row, smart, rest, gap }) => (
            <li key={row.asset} className="space-y-3 rounded-lg border border-border-subtle bg-bg-primary p-3">
              <div className="flex flex-wrap items-baseline justify-between gap-x-2 gap-y-1">
                <h3 className="text-sm font-semibold text-text-primary">{row.asset}</h3>
                <span className="text-xs tabular-nums text-text-muted" title="Difference in long share between groups">
                  {Number(gap.toFixed(1))} pp gap
                </span>
              </div>
              <PositionMix label="Largest wallets" long={smart} notional={row.smart_notional_usd} wallets={row.smart_whales} />
              <PositionMix label="Other tracked wallets" long={rest} notional={row.rest_notional_usd} wallets={row.rest_whales} />
            </li>
          ))}
        </ul>
      ) : <p className="mt-4 text-sm text-text-muted">Waiting for positions from both groups.</p>}
    </section>
  );
}
