import { DashboardLayout } from "@/components/layout/DashboardLayout";
import { AlertPreferences } from "@/components/ui/AlertPreferences";
import { publicTelegramUrl } from "@/lib/public-web";
import {
  PageHeader,
  StatCard,
} from "@/components/ui/DataTable";
import { AlertFeed } from "@/components/ui/AlertFeed";
import { BetaVisit } from "@/components/ui/BetaVisit";
import { ExternalLink, Send } from "lucide-react";
import {
  getAlertsHistory,
  getAlertDeliverySummary,
  getPipelineStatus,
  formatTimeAgo,
} from "@/lib/api";

const alertTypes = {
  move: "Whale moves",
  risk: "Liquidation risk",
  market: "Market moves",
  brief: "Market brief",
} as const;
const minimums = { "500000": "$500K", "2000000": "$2M", "10000000": "$10M" } as const;

function alertGroup(event: string): keyof typeof alertTypes | undefined {
  if (event.startsWith("whale_move_") || event.startsWith("big_trade_")) return "move";
  if (["liq_proximity", "squeeze_risk", "liq_cluster_danger", "verified_liquidation"].includes(event)) return "risk";
  if (event === "market_acceleration" || event === "market_consensus") return "market";
  if (event === "market_brief" || event === "channel_digest") return "brief";
}

export default async function AlertsPage({ searchParams }: {
  searchParams: Promise<{ asset?: string; watch?: string; type?: string; min?: string }>;
}) {
  const [alerts, pipeline, delivery] = await Promise.all([
    getAlertsHistory(),
    getPipelineStatus(),
    getAlertDeliverySummary(),
  ]);
  const params = await searchParams;
  const assets = [...new Set(["BTC", "HYPE", ...alerts.flatMap(alert => alert.asset ? [alert.asset] : [])])].sort();
  const asset = typeof params.asset === "string" && assets.includes(params.asset) ? params.asset : "";
  const watch = typeof params.watch === "string" ? [...new Set(params.watch.slice(0, 240).toUpperCase().split(",")
    .map(value => value.trim()).filter(value => /^[A-Z0-9:_-]{1,24}$/.test(value)))].slice(0, 12) : [];
  const type = typeof params.type === "string" && Object.hasOwn(alertTypes, params.type) ? params.type : "";
  const min = typeof params.min === "string" && Object.hasOwn(minimums, params.min) ? params.min : "";
  const filtered = Boolean(asset || watch.length || type || min);
  const matching = alerts.filter(alert =>
    (!asset || alert.asset === asset) &&
    (!watch.length || watch.includes(alert.asset?.toUpperCase() ?? "")) &&
    (!type || alertGroup(alert.event_type) === type) &&
    (!min || (alert.event_size_usd ?? 0) >= Number(min))
  );
  const publicWeb = process.env.PUBLIC_WEB_ENABLED === "true";
  const configuredChannel = process.env.TELEGRAM_PUBLIC_CHANNEL_URL?.trim() ||
    process.env.NEXT_PUBLIC_TELEGRAM_CHANNEL_URL?.trim();
  const telegramChannelUrl = publicWeb ? publicTelegramUrl(configuredChannel) : configuredChannel;

  return (
    <DashboardLayout>
      <PageHeader
        title="Telegram Alerts"
        description="Big whale moves, liquidation risk, and market reads in one channel"
      />

      <section className="mb-6 rounded-xl border border-border bg-bg-surface p-5">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-start gap-3">
            <div className="mt-0.5 rounded-lg bg-accent/10 p-2 text-accent">
              <Send className="h-4 w-4" />
            </div>
            <div>
              <h2 className="font-medium text-text-primary">Get alerts on Telegram</h2>
              <p className="mt-1 text-sm text-text-muted">
                Join the channel for major whale moves, liquidation risk, and scheduled market briefs.
              </p>
            </div>
          </div>
          {telegramChannelUrl ? (
            <a
              href={telegramChannelUrl}
              target="_blank"
              rel="noreferrer"
              className="inline-flex shrink-0 items-center justify-center gap-2 rounded-lg bg-accent px-4 py-2 text-sm font-medium text-bg-primary transition-colors hover:bg-accent/90"
            >
              Join Telegram
              <ExternalLink className="h-4 w-4" />
            </a>
          ) : (
            <p className="text-sm text-text-muted">
              {publicWeb ? "Free channel signups are currently unavailable." : "Channel access is shared with invited beta users."}
            </p>
          )}
        </div>
      </section>

      <section className="mb-6 rounded-xl border border-border bg-bg-surface p-5 text-sm text-text-muted">
        <h2 className="font-medium text-text-primary">Before you join</h2>
        <p className="mt-2">
          All subscribers receive the same channel posts. Coin filters and
          personal alert switches are not available yet. No wallet connection
          or private key is needed to read the channel.
        </p>
        <details className="mt-4">
          <summary className="cursor-pointer text-text-primary">Alert types and timing</summary>
          <ul className="mt-3 list-disc space-y-2 pl-5">
            <li>WHALE MOVE / BIG TRADE: a tracked position changed. “This move” explains the change; “Total position” is the accumulated holding. Only verified fills show a trade price.</li>
            <li>LIQ WATCH / DANGER: a tracked position is close to its reported liquidation price. These warnings use actual wallet liquidation prices.</li>
            <li>Market Brief: scheduled around 09:00 Korea time and 09:00 New York time, when a brief is available. During a channel trial, only the selected session may be sent. New York time follows daylight saving time.</li>
            <li>Other market reads appear when their thresholds are met. Hourly limits and cooldowns reduce repeated posts, so not every change gets an alert.</li>
          </ul>
          <p className="mt-3">Updates can be delayed by collection or delivery failures. Check the message time and verified wallet details before acting. Quiet periods do not mean that there is no market risk.</p>
        </details>
        <details className="mt-4">
          <summary className="cursor-pointer text-text-primary">Join, mute, or leave</summary>
          <p className="mt-3">Use Join Telegram above, then join the channel in Telegram. Private channels may require the invite shared by the operator.</p>
          <p className="mt-2">Mute notifications in the Telegram channel to keep reading without alerts. To unsubscribe from all posts, leave the channel from its menu. You can return using a valid channel or invite link.</p>
        </details>
      </section>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
        <StatCard
          label="Total Alerts"
          value={String(alerts.length)}
          change={
            pipeline.telegram_configured
              ? "Alert bot connected"
              : "Local queue mode"
          }
          positive={pipeline.telegram_configured}
        />
        <StatCard
          label="Sent (24h)"
          value={String(delivery.sent)}
          change={
            delivery.delivery_rate_pct != null
              ? `${delivery.delivery_rate_pct.toFixed(0)}% delivered`
              : "No attempts yet"
          }
          positive={delivery.failed === 0}
        />
        <StatCard
          label="Queued (24h)"
          value={String(delivery.queued)}
          change={delivery.queued === 0 ? "No queued records" : "Stored locally · not sent"}
          positive={delivery.queued === 0}
        />
        <StatCard
          label="Delivery failures"
          value={String(delivery.failed)}
          change={
            delivery.last_failed_at
              ? `Last ${formatTimeAgo(delivery.last_failed_at)}`
              : pipeline.last_alert_at
                ? `Last alert ${formatTimeAgo(pipeline.last_alert_at)}`
                : "No alerts yet"
          }
          positive={delivery.failed === 0}
        />
      </div>

      <section aria-labelledby="history-heading" className="space-y-3">
        <h2 id="history-heading" className="text-lg font-semibold text-text-primary">Recent alerts</h2>
        <p className="text-sm text-text-muted">Filter this web history. The Telegram channel sends the same posts to all subscribers.</p>
        <form method="get" action="/alerts" className="dashboard-filters grid grid-cols-2 items-end gap-3 sm:flex sm:flex-wrap">
          <label className="col-span-2 flex min-w-0 flex-col gap-1 text-sm text-text-muted">
            Watchlist (up to 12 assets)
            <input name="watch" maxLength={240} defaultValue={watch.join(", ")} placeholder="BTC, ETH, HYPE"
              className="rounded-lg border border-border bg-bg-surface px-3 py-2 text-text-primary" />
          </label>
          <label className="flex min-w-0 flex-col gap-1 text-sm text-text-muted">
            Asset
            <select name="asset" defaultValue={asset} className="rounded-lg border border-border bg-bg-surface px-3 py-2 text-text-primary">
              <option value="">All assets</option>
              {assets.map(value => <option key={value}>{value}</option>)}
            </select>
          </label>
          <label className="flex min-w-0 flex-col gap-1 text-sm text-text-muted">
            Alert type
            <select name="type" defaultValue={type} className="rounded-lg border border-border bg-bg-surface px-3 py-2 text-text-primary">
              <option value="">All types</option>
              {Object.entries(alertTypes).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
            </select>
          </label>
          <label className="flex min-w-0 flex-col gap-1 text-sm text-text-muted">
            Minimum size
            <select name="min" defaultValue={min} className="rounded-lg border border-border bg-bg-surface px-3 py-2 text-text-primary">
              <option value="">Any size</option>
              {Object.entries(minimums).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </label>
          <button type="submit" className="min-h-11 rounded-lg border border-border px-4 py-2 text-sm text-text-primary hover:border-accent sm:min-h-0">Apply filters</button>
          {filtered ? <a href="/alerts" className="px-2 py-2 text-sm text-accent hover:underline">Clear</a> : null}
          <AlertPreferences />
        </form>
        {min ? <p className="text-xs text-text-muted">Uses the amount moved for whale alerts and position size for liquidation risk. Rows without a recorded size are excluded.</p> : null}
        {filtered ? <p className="text-sm text-text-muted">{matching.length} of {alerts.length} recent alerts match</p> : null}
        <AlertFeed alerts={matching} limit={100} emptyMessage={filtered ? "No recent alerts match these filters." : undefined} />
        {process.env.BETA_METRICS_ENABLED === "true" ? <BetaVisit event="alerts_view" /> : null}
      </section>
    </DashboardLayout>
  );
}
