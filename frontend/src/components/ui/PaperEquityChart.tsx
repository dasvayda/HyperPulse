import type { PaperEquityPoint } from "@/types";
import { LocalDateTime } from "@/components/ui/LocalDateTime";
import { paperEquityLayout } from "@/lib/paper-equity";

export function PaperEquityChart({ points }: { points: PaperEquityPoint[] }) {
  const chart = paperEquityLayout(points);
  if (!chart) {
    return (
      <div className="h-64 rounded-xl border border-dashed border-border bg-bg-primary/30 flex items-center justify-center text-sm text-text-dim">
        Equity curve appears after two hourly snapshots.
      </div>
    );
  }
  return (
    <div className="rounded-xl border border-border bg-bg-primary/30 p-4">
      <div className="flex items-center gap-4 mb-3 text-xs text-text-muted">
        <span className="flex items-center gap-1.5">
          <span className="h-0.5 w-4 bg-accent" /> HyperPulse
        </span>
        <span className="flex items-center gap-1.5">
          <span className="h-0.5 w-4 bg-text-muted" /> BTC hold
        </span>
        <span className="ml-auto">
          ${chart.min.toFixed(2)} – ${chart.max.toFixed(2)}
        </span>
      </div>
      <svg viewBox="0 0 100 100" className="h-60 w-full" preserveAspectRatio="none" role="img" aria-label="Paper portfolio equity curve">
        {[8, 29, 50, 71, 92].map((y) => (
          <line key={y} x1="0" x2="100" y1={y} y2={y} stroke="currentColor" className="text-border" strokeWidth="0.35" />
        ))}
        {chart.benchmarkPath && (
          <path d={chart.benchmarkPath} fill="none" stroke="#8b949e" strokeWidth="1.2" vectorEffect="non-scaling-stroke" />
        )}
        <path d={chart.strategyPath} fill="none" stroke="#00ffa3" strokeWidth="1.8" vectorEffect="non-scaling-stroke" />
        {chart.plotted.map((point, index) => (point.gap || chart.plotted[index + 1]?.gap) && (
          <rect key={index} x={point.x - 0.35} y={point.strategy - 0.6} width="0.7" height="1.2" className="fill-accent" />
        ))}
      </svg>
      <div className="mt-2 flex flex-wrap justify-between gap-2 text-xs text-text-dim">
        <LocalDateTime value={chart.firstAt} />
        <LocalDateTime value={chart.lastAt} />
      </div>
      {chart.hasGap ? <p className="mt-2 text-xs text-text-muted">Breaks mark missing hourly evaluations.</p> : null}
    </div>
  );
}
