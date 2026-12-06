export interface LiquidationWindow {
  status: "ok" | "partial" | "unavailable";
  gap: boolean;
  long_usd: number | null;
  short_usd: number | null;
  observed_long_usd: number;
  observed_short_usd: number;
  events: number;
}

interface WatchedLiquidationFill {
  id: string; wallet: string; asset: string; side: "long" | "short";
  size_usd: number; price: number; event_at: string; tx_hash: string;
}

export interface WatchedLiquidations {
  scope: "watched_wallets";
  source: string;
  wallets: string[];
  as_of: string;
  windows: Record<"1h" | "4h" | "24h", LiquidationWindow>;
  recent_events: WatchedLiquidationFill[];
  large_fills?: WatchedLiquidationFill[];
  large_fill_min_usd?: number;
}

export function largeLiquidationStatus(sample: WatchedLiquidations | null) {
  const coverage = sample?.windows["24h"];
  if (!sample?.large_fills || !coverage || coverage.status === "unavailable") return "Feed unavailable";
  if (coverage.status === "partial" || coverage.gap) return "Partial coverage";
  return "Full sample coverage";
}

export function sampleAmounts(window?: LiquidationWindow) {
  const complete = window?.status === "ok" && !window.gap
    && window.long_usd != null && window.short_usd != null;
  return {
    available: complete || window?.status === "partial",
    complete,
    long: complete ? window.long_usd! : window?.observed_long_usd ?? 0,
    short: complete ? window.short_usd! : window?.observed_short_usd ?? 0,
  };
}
