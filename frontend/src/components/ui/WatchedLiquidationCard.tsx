import Link from "next/link";
import { StatCard } from "./DataTable";
import { formatTimeAgo, formatUsd } from "@/lib/api";
import { largeLiquidationStatus, sampleAmounts, type WatchedLiquidations } from "@/lib/liquidation-sample";

export function LargeLiquidationCard({ sample }: { sample: WatchedLiquidations | null }) {
  const largest = sample?.large_fills?.[0];
  const coverage = largeLiquidationStatus(sample);
  const minimum = sample?.large_fill_min_usd;
  return <Link href="/liquidations#large-liquidations" className="block rounded-xl focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent">
    <StatCard label="Largest watched liquidation fill · 24h"
      value={largest ? formatUsd(largest.size_usd) : coverage === "Feed unavailable" ? "Unavailable" : "None observed"}
      details={largest ? [{ label: largest.asset, value: largest.side === "long" ? "Long liquidated" : "Short liquidated" }] : []}
      change={[sample?.wallets.length ? `${sample.wallets.length} watched wallets` : null,
        minimum ? `${formatUsd(minimum)} minimum per fill` : null, coverage,
        largest ? formatTimeAgo(largest.event_at) : null].filter(Boolean).join(" · ")} />
  </Link>;
}

export function WatchedLiquidationCard({ sample, window }: {
  sample: WatchedLiquidations | null; window: "1h" | "4h" | "24h";
}) {
  const amounts = sampleAmounts(sample?.windows[window]);
  const partialZero = amounts.available && !amounts.complete && amounts.long + amounts.short === 0;
  return <Link href="/liquidations#watched-liquidations" className="block rounded-xl focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent">
    <StatCard label={`Watched liquidations · ${window}`}
      value={!amounts.available ? "Unavailable" : partialZero ? "None observed" : formatUsd(amounts.long + amounts.short)}
      change={`${sample?.wallets.length ?? 0} wallets · ${amounts.complete ? "Full sample window" : amounts.available ? "Observed only · partial coverage" : "Feed offline / not ready"}`}
      details={amounts.available && !partialZero ? [
        { label: "Longs", value: formatUsd(amounts.long), tone: "negative" },
        { label: "Shorts", value: formatUsd(amounts.short), tone: "positive" },
      ] : []} />
  </Link>;
}
