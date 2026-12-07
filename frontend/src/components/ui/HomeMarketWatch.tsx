"use client";

import Link from "next/link";
import { useEffect, useState, type ReactNode } from "react";
import { formatFundingPct, formatPct, formatPrice, formatTimeAgo, formatUsd } from "@/lib/api";
import type { WatchedLiquidations } from "@/lib/liquidation-sample";
import type { LiquidationZone, MarketPulse, MarketStatus, MarketWatchAsset, WhaleAlert } from "@/types";

const choices = ["BTC", "HYPE", "Market"] as const;
type Choice = (typeof choices)[number];
const preferenceKey = "hyperpulse-home-market";
const actions = { entry: "opened", increase: "increased", reduce: "reduced", close: "closed", flip: "flipped to" };

function Metric({ label, children }: { label: string; children: ReactNode }) {
  return <div className="min-w-0">
    <dt className="text-xs text-text-muted">{label}</dt>
    <dd className="mt-0.5 text-sm font-semibold tabular-nums text-text-primary">{children}</dd>
  </div>;
}

function PositionChange({ alert, stale, market, asOf }: { alert?: WhaleAlert; stale: boolean; market: Choice; asOf: number }) {
  const href = market === "Market" ? "/whale-alerts" : `/whale-alerts?asset=${market}`;
  const at = alert && (alert.position_observed_at ?? alert.timestamp);
  const action = alert?.position_change ? actions[alert.position_change] : "updated";
  const amount = alert?.execution?.verified ? alert.execution.notional_usd : Math.abs(alert?.size_delta_usd ?? 0);
  return <div className="border-t border-border pt-3">
    <p className="text-xs text-text-muted">Latest tracked whale move</p>
    {alert && at ? <>
      <p className="mt-1 text-sm font-semibold text-text-primary">
        {alert.trader_alias} {action} {alert.asset} {alert.side}{amount > 0 ? ` · ${formatUsd(amount)}` : ""}
      </p>
      <p className="mt-1 text-xs text-text-muted">
        {alert.execution?.verified ? "Verified fill" : "Position snapshot change"} · <time dateTime={at} title={at}>{formatTimeAgo(at, asOf)}</time>
      </p>
    </> : <p className="mt-1 text-sm text-text-muted">{stale ? "Whale updates unavailable." : "No recent move in the tracked feed."}</p>}
    <Link href={href} className="mt-1 inline-block text-xs text-accent hover:underline">View whale moves →</Link>
  </div>;
}

export function HomeMarketWatch({ markets, alerts, zones, sample, market, pulse, whalesCurrent, asOf }: {
  markets: MarketWatchAsset[];
  alerts: WhaleAlert[];
  zones: LiquidationZone[];
  sample: WatchedLiquidations | null;
  market: MarketStatus;
  pulse: MarketPulse;
  whalesCurrent: boolean;
  asOf: number;
}) {
  const [choice, setChoice] = useState<Choice>("BTC");
  useEffect(() => {
    try {
      const stored = localStorage.getItem(preferenceKey);
      if (stored === "HYPE" || stored === "Market") setChoice(stored);
    } catch { /* Storage can be disabled. */ }
  }, []);

  const all = choice === "Market";
  const tick = markets.find(item => item.asset === choice);
  const observedAt = all ? market.last_snapshot_at : tick?.observed_at;
  const observedAge = observedAt ? asOf - Date.parse(observedAt) : NaN;
  const fresh = observedAge >= 0 && observedAge <= 3 * 60 * 1000;
  const selected = (asset: string) => all || asset === choice;
  const latestMove = alerts.filter(item => {
    const age = asOf - Date.parse(item.position_observed_at ?? item.timestamp);
    return selected(item.asset) && age >= 0 && age < 24 * 60 * 60 * 1000;
  }).sort((a, b) => Date.parse(b.position_observed_at ?? b.timestamp) - Date.parse(a.position_observed_at ?? a.timestamp))[0];
  const nearZone = fresh && whalesCurrent ? zones.find(zone => {
    const age = asOf - Date.parse(zone.observed_at ?? "");
    return selected(zone.asset) && Math.abs(zone.distance_pct) <= 5 && age >= 0 && age <= 3 * 60 * 1000;
  }) : undefined;
  const observedFill = sample?.recent_events.find(fill => selected(fill.asset));
  const coverage = sample?.windows["24h"];
  const observedEmpty = coverage?.status === "ok" || coverage?.status === "partial";
  const funding = tick?.funding_rate;

  return <section aria-labelledby="home-market-watch" className="mb-6 rounded-xl border border-border bg-bg-surface p-4 sm:p-5">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <h2 id="home-market-watch" className="text-base font-semibold text-text-primary">Market watch</h2>
      <div role="group" aria-label="Market view" className="flex gap-1">
        {choices.map(item => <button key={item} type="button" aria-pressed={choice === item}
          className="rounded-lg border border-border px-2.5 py-1.5 text-xs text-text-muted hover:text-text-primary aria-pressed:border-accent/50 aria-pressed:bg-accent/10 aria-pressed:text-accent"
          onClick={() => {
            setChoice(item);
            try { localStorage.setItem(preferenceKey, item); } catch { /* Page state still works. */ }
          }}>{item === "Market" ? "All markets" : item}</button>)}
      </div>
    </div>

    <dl className="my-3 grid grid-cols-2 gap-2 sm:grid-cols-4" aria-label={`${choice} metrics`}>
      {all ? <>
        <Metric label="Top asset by 24h volume">{fresh && market.top_asset ? market.top_asset : "—"}</Metric>
        <Metric label={`24h volume (${pulse.scope})`}>{fresh && pulse.vol_usd_24h > 0 ? formatUsd(pulse.vol_usd_24h) : "—"}</Metric>
        <Metric label={`Open interest (${pulse.scope})`}>{fresh && pulse.oi_usd > 0 ? formatUsd(pulse.oi_usd) : "—"}</Metric>
        <Metric label="Open interest change · ~1h">{fresh && pulse.oi_delta_pct != null ? formatPct(pulse.oi_delta_pct) : "—"}</Metric>
      </> : <>
        <Metric label={`${choice} mark price`}>{tick ? formatPrice(tick.mark_price, tick.asset) : "—"}</Metric>
        <Metric label="Price change · ~1h">{tick?.price_change_1h_pct != null ? formatPct(tick.price_change_1h_pct) : "—"}</Metric>
        <Metric label="Funding rate · 1h">{funding != null ? `${formatFundingPct(funding)} · ${funding > 0 ? "Longs pay" : funding < 0 ? "Shorts pay" : "Flat"}` : "—"}</Metric>
        <Metric label="Open interest change · ~1h">{tick?.open_interest_change_1h_pct != null ? formatPct(tick.open_interest_change_1h_pct) : "—"}</Metric>
      </>}
    </dl>
    <p className="mb-3 text-xs text-text-muted">
      Hyperliquid · {observedAt ? <><time dateTime={observedAt} title={observedAt}>{formatTimeAgo(observedAt, asOf)}</time>{fresh ? "" : " · Delayed"}</> : "Market snapshot unavailable"}
    </p>

    <PositionChange alert={latestMove} stale={!whalesCurrent} market={choice} asOf={asOf} />
    <div className="mt-3 grid gap-3 border-t border-border pt-3 sm:grid-cols-2">
      <div>
        <Link href="/liquidations#tracked-liquidation-zones" className="text-xs text-accent hover:underline">Tracked liquidation risk →</Link>
        <p className="mt-1 text-sm text-text-primary">
          {nearZone ? `${nearZone.asset} ${nearZone.side} · ${Math.abs(nearZone.distance_pct)}% away · ${formatUsd(nearZone.size_usd)} at risk`
            : fresh && whalesCurrent ? "No tracked zone within 5% in this view." : "Fresh risk data unavailable."}
        </p>
        {nearZone?.observed_at ? <p className="text-xs text-text-muted">{nearZone.source === "liquidationPx" ? "Hyperliquid liquidation price" : "Estimated liquidation price"} · {formatTimeAgo(nearZone.observed_at, asOf)}</p> : null}
      </div>
      <div>
        <Link href="/liquidations#large-liquidations" className="text-xs text-accent hover:underline">Watched liquidation fills · 24h →</Link>
        <p className="mt-1 text-sm text-text-primary">
          {observedFill ? `${observedFill.asset} ${observedFill.side} liquidated · ${formatUsd(observedFill.size_usd)} · ${formatTimeAgo(observedFill.event_at, asOf)}`
            : observedEmpty ? "None in the recent watched feed." : "Watched feed unavailable."}
        </p>
        {sample?.wallets.length ? <p className="text-xs text-text-muted">{sample.wallets.length} watched wallets · {coverage?.status === "unavailable" ? "Feed unavailable" : coverage?.gap ? "Partial coverage" : "Full sample window"}</p> : null}
      </div>
    </div>
  </section>;
}
