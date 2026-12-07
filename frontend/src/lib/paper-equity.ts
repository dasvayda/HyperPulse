import type { PaperEquityPoint } from "../types";

const HOUR_MS = 3_600_000;

export function paperEquityLayout(points: PaperEquityPoint[]) {
  const ordered = points.map(point => ({ point, at: Date.parse(point.created_at) }))
    .filter(({ point, at }) => Number.isFinite(at) && Number.isFinite(point.nav))
    .sort((a, b) => a.at - b.at);
  const first = ordered[0];
  const last = ordered[ordered.length - 1];
  if (!first || !last || first.at === last.at) return null;

  const values = ordered.flatMap(({ point }) => point.benchmark_nav != null && Number.isFinite(point.benchmark_nav)
    ? [point.nav, point.benchmark_nav] : [point.nav]);
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = Math.max(max - min, 0.01);
  let hasGap = false;
  const plotted = ordered.map(({ point, at }, index) => {
    const gap = index > 0 && Math.floor(at / HOUR_MS) - Math.floor(ordered[index - 1].at / HOUR_MS) > 1;
    hasGap ||= gap;
    const x = 1 + 98 * (at - first.at) / (last.at - first.at);
    const y = (value: number) => 92 - ((value - min) / span) * 84;
    return { x, gap, strategy: y(point.nav), benchmark: point.benchmark_nav != null && Number.isFinite(point.benchmark_nav)
      ? y(point.benchmark_nav) : null };
  });

  function pathFor(key: "strategy" | "benchmark") {
    let previous = false;
    return plotted.map(point => {
      const y = point[key];
      const command = previous && !point.gap ? "L" : "M";
      previous = y != null;
      return y == null ? "" : `${command}${point.x.toFixed(2)},${y.toFixed(2)}`;
    }).filter(Boolean).join(" ");
  }

  return { plotted, min, max, hasGap, strategyPath: pathFor("strategy"), benchmarkPath: pathFor("benchmark"),
    firstAt: first.point.created_at, lastAt: last.point.created_at };
}
