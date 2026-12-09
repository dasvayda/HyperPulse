import Link from "next/link";
import { cookies, headers } from "next/headers";
import { timingSafeEqual } from "node:crypto";
import { DashboardLayout } from "@/components/layout/DashboardLayout";
import { PageHeader } from "@/components/ui/DataTable";
import { matchesBetaLogin } from "@/lib/beta-access";
import { LocalDateTime } from "@/components/ui/LocalDateTime";
import { BetaVisit } from "@/components/ui/BetaVisit";
import { whaleEvidenceSummary } from "@/lib/whale-evidence";

export const dynamic = "force-dynamic";

const outcomeLabels: Record<string, string> = {
  original_liquidation: "Warned position liquidated",
  reentry_liquidation: "Liquidation after re-entry",
  closed_reentered: "Warned position closed, then reopened",
  closed: "Warned position closed",
  reduced: "Position reduced",
  risk_eased: "Liquidation risk eased in the latest observation",
  level_crossed: "Warning price crossed · liquidation unconfirmed",
  unconfirmed: "Liquidation unconfirmed",
};

type LiquidationOutcome = {
  from: string; until: string;
  positions: {
    wallet: string; asset: string; side: string; status: string;
    events: { id: string; event_at: string; size_usd: number; quantity: number;
      tx_hash: string; remaining_quantity: number; partial: boolean; relation: string }[];
  }[];
};

type Evidence = {
  kind: string; created_at: string;
  inputs: Record<string, unknown>;
  liquidation_outcome?: LiquidationOutcome;
  outputs?: { event_type?: string; title?: string; message?: string };
  context: {
    scope: string; rank_policy: string;
    rankings: { address: string; rank: number; smart_money_rank: number | null; smart_money_score: number }[];
    size_ranks: { address: string; size_rank: number }[];
    positions: { trader_address: string; asset: string; side: string; size_usd: number }[];
    market: Record<string, unknown>; collectors: Record<string, unknown>;
    flows: { wallet: string; asset: string; previous_usd: number; current_usd: number; delta_usd: number; as_of: string }[];
    flow_capture?: { total_rows: number; included_rows: number; truncated: boolean; summary_truncated: boolean; window_start: string; window_end: string };
    flow_summary?: { wallet: string; asset: string; net_delta_usd: number; observations: number }[];
    liquidation_coverage: { status: string; scope: string; gap: boolean };
  };
};

export default async function EvidencePage({ params, searchParams }: {
  params: Promise<{ id: string }>; searchParams: Promise<{ from?: string }>;
}) {
  const { id } = await params;
  let evidence: Evidence | null = null;
  if (/^[0-9a-f]{64}$/.test(id)) {
    try {
      const base = process.env.API_URL ?? "http://127.0.0.1:8100";
      const token = process.env.EVIDENCE_ACCESS_TOKEN;
      const presented = (await cookies()).get("evidence_access")?.value ?? "";
      const authorized = token && Buffer.byteLength(token) === Buffer.byteLength(presented) &&
        timingSafeEqual(Buffer.from(token), Buffer.from(presented));
      const beta = process.env.BETA_ACCESS_ENABLED === "true";
      const betaAuthorized = beta && process.env.BETA_API_TOKEN && await matchesBetaLogin(
        (await headers()).get("authorization"), process.env.BETA_ACCESS_PASSWORD ?? "",
      );
      if ((beta && (!betaAuthorized || !token)) || (!beta && token && !authorized)) {
        throw new Error("Evidence access required");
      }
      const response = await fetch(`${base}/api/v2/evidence/${id}`, {
        cache: "no-store", signal: AbortSignal.timeout(10_000),
        headers: {
          ...(token ? { "X-Evidence-Token": token } : {}),
          ...(process.env.BETA_API_TOKEN ? { "X-Beta-Api-Token": process.env.BETA_API_TOKEN } : {}),
        },
      });
      if (response.ok) evidence = await response.json();
    } catch { /* The page keeps unavailable evidence explicit. */ }
  }
  const context = evidence?.context;
  const eventType = evidence?.outputs?.event_type;
  const isWhaleMove = !eventType || eventType.startsWith("whale_move_") || eventType.startsWith("big_trade_");
  const whale = evidence?.kind === "alert" && isWhaleMove ? whaleEvidenceSummary(evidence.inputs) : null;
  const usd = (n: number) => new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 4 }).format(n);
  const fromTelegram = (await searchParams).from === "telegram";
  const outcome = evidence?.liquidation_outcome;
  const trigger = evidence?.inputs.trigger as { warning_evidence_id?: string; tx_hash?: string } | undefined;
  const priorWarning = trigger?.warning_evidence_id;
  const verifiedTx = eventType === "verified_liquidation" ? trigger?.tx_hash : undefined;
  return <DashboardLayout>
    <PageHeader title="Signal evidence" description="Saved inputs at the time of this read. Current rankings may differ." />
    {!evidence || !context ? <p className="text-text-muted">Evidence unavailable or access is restricted. No current data has been substituted.</p> :
      <section className="space-y-5 rounded-xl border border-border bg-bg-surface p-5 text-sm text-text-muted break-words">
        {whale ? <div className="space-y-2 border-b border-border pb-4">
          <h2 className="font-semibold text-text-primary">{whale.asset} · {whale.side} · {whale.action}</h2>
          <p><Link href={`/traders/${whale.address}`} className="text-accent hover:underline">{whale.address}</Link></p>
          <p>Position observed: {whale.observed || "Time unavailable"}</p>
          {whale.fill !== null ? <p>Verified fills for this move: {usd(whale.fill)}
            {whale.low !== null ? ` @ ${usd(whale.low)}${whale.high !== null && usd(whale.high) !== usd(whale.low) ? `–${usd(whale.high)}` : ""}` : ""}</p>
            : <p>This move: snapshot observation · fill price not verified</p>}
          {whale.delta !== null ? <p>Snapshot change: {usd(whale.delta)}</p> : null}
          {whale.total !== null ? <p>Position at last observation: {usd(whale.total)}</p> : null}
          {whale.priorTrim !== null ? <p>Earlier verified trim: {usd(whale.priorTrim)} · not part of this move</p> : null}
        </div> : null}
        {!whale && evidence.kind === "alert" && evidence.outputs?.title ? <div className="space-y-2 border-b border-border pb-4">
          <h2 className="font-semibold text-text-primary">{evidence.outputs.title}</h2>
          {evidence.outputs.message?.split("\n")
            .filter(line => line && line !== evidence.outputs?.title && !line.startsWith("<a "))
            .map((line, i) => <p key={i}>{line}</p>)}
        </div> : null}
        {priorWarning && /^[0-9a-f]{64}$/.test(priorWarning) ? (
          <Link href={`/evidence/${priorWarning}`} className="text-accent hover:underline">View the earlier risk warning →</Link>
        ) : null}
        {verifiedTx && /^0x[0-9a-f]{64}$/i.test(verifiedTx) ? (
          <a href={`https://hypurrscan.io/tx/${verifiedTx}`} className="block text-accent hover:underline">View verified liquidation transaction →</a>
        ) : null}
        {outcome ? <section className="space-y-3 border-b border-border pb-5" aria-labelledby="outcome-heading">
          <h2 id="outcome-heading" className="text-base font-semibold text-text-primary">After the liquidation warning</h2>
          <p><LocalDateTime value={outcome.from} /> – <LocalDateTime value={outcome.until} /></p>
          <ul className="divide-y divide-border">
            {outcome.positions.map(position => <li key={`${position.wallet}:${position.asset}:${position.side}`} className="space-y-1.5 py-3">
              <Link className="text-accent hover:underline" href={`/traders/${position.wallet}`}>
                {position.wallet.slice(0, 6)}…{position.wallet.slice(-4)} · {position.asset} {position.side}
              </Link>
              <p className="font-medium text-text-primary">{outcomeLabels[position.status] ?? outcomeLabels.unconfirmed}</p>
              {position.events.map(event => <div key={event.id} className="space-y-1">
                <p>{event.relation === "reentered" ? "Re-entered position · " : ""}
                  {event.partial ? "Partial liquidation" : "Full liquidation"} · {usd(event.size_usd)} · <LocalDateTime value={event.event_at} />
                </p>
                <p>Remaining after the event: {event.remaining_quantity.toLocaleString(undefined, { maximumFractionDigits: 8 })} {position.asset}</p>
                <a className="text-accent hover:underline" href={`https://hypurrscan.io/tx/${event.tx_hash}`}>View verified transaction →</a>
              </div>)}
            </li>)}
          </ul>
        </section> : null}
        {process.env.BETA_METRICS_ENABLED === "true" ? <BetaVisit event={fromTelegram && evidence.kind === "alert" ? "telegram_evidence" : "evidence_view"} subject={id} /> : null}
        <p>Saved {evidence.created_at} · {evidence.kind} · Tracked wallet sample</p>
        <p>Liquidations: {context.liquidation_coverage.status} · {context.liquidation_coverage.scope} · {context.liquidation_coverage.gap ? "Coverage has gaps" : "Observed window complete"}. Market-wide coverage unavailable.</p>
        <p>Size rank compares tracked account sizes. Smart Money rank compares scores within the size-selected cohort. Neither is a rating of this trade.</p>
        <details open={!whale}><summary className="cursor-pointer text-text-primary">Wallets and positions at signal time</summary>
          <div className="mt-3 space-y-3">{context.positions.map((position, index) => {
            const ranking = context.rankings.find(r => r.address.toLowerCase() === position.trader_address.toLowerCase());
            const size = context.size_ranks.find(r => r.address.toLowerCase() === position.trader_address.toLowerCase());
            return <p key={index}><Link className="text-accent" href={`/traders/${position.trader_address}`}>{position.trader_address}</Link><br />
              {position.asset} · {position.side} · ${position.size_usd.toLocaleString()} · Size #{size?.size_rank ?? "unavailable"} · Smart Money #{ranking?.smart_money_rank ?? "outside cohort"} · Score {ranking?.smart_money_score ?? "unavailable"}</p>;
          })}{!context.positions.length && <p>No wallet positions recorded in this snapshot.</p>}</div>
        </details>
        <details><summary className="cursor-pointer text-text-primary">Position changes (snapshot changes, not verified fills)</summary>
          {context.flow_capture ? <p className="mt-3">Latest {context.flow_capture.included_rows} of {context.flow_capture.total_rows} observations shown · {context.flow_capture.window_start} to {context.flow_capture.window_end}. {context.flow_capture.truncated ? "Raw preview is limited; wallet totals below cover the window." : ""} {context.flow_capture.summary_truncated ? "Wallet totals are also limited." : ""}</p> : null}
          <div className="mt-3 space-y-2">{context.flows.map((flow, i) => <p key={i}>{flow.wallet} · {flow.asset} · ${flow.previous_usd} → ${flow.current_usd} · delta ${flow.delta_usd} · {flow.as_of}</p>)}
          {!context.flows.length && <p>No recent position changes recorded.</p>}</div>
          {context.flow_summary?.length ? <details className="mt-3"><summary className="cursor-pointer text-text-primary">Net position changes by wallet</summary><div className="mt-3 space-y-2">{context.flow_summary.map(row => <p key={`${row.wallet}-${row.asset}`}>{row.wallet} · {row.asset} · net {usd(row.net_delta_usd)} · {row.observations} observations</p>)}</div></details> : null}
        </details>
        <details><summary className="cursor-pointer text-text-primary">Market inputs and source times</summary>
          <pre className="mt-3 whitespace-pre-wrap break-all text-xs">{JSON.stringify({ inputs: evidence.inputs, market: context.market, sources: context.collectors }, null, 2)}</pre>
        </details>
      </section>}
  </DashboardLayout>;
}
