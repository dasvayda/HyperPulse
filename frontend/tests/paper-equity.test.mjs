import assert from "node:assert/strict";
import test from "node:test";
import { paperEquityLayout } from "../src/lib/paper-equity.ts";

test("paper equity uses elapsed time and skips missing observation hours", () => {
  const point = (hour, benchmark_nav) => ({ created_at: `2026-12-07T${hour}:00:00Z`, nav: 1000, benchmark_nav });
  const layout = paperEquityLayout([point("09", 998), point("04", 999), point("05", null), point("10", 1001)]);
  assert.ok(layout.hasGap);
  assert.ok(layout.plotted[1].x - layout.plotted[0].x < layout.plotted[2].x - layout.plotted[1].x);
  assert.equal(layout.strategyPath.match(/M/g).length, 2);
  assert.equal(layout.strategyPath.match(/L/g).length, 2);
  assert.equal(layout.benchmarkPath.match(/M/g).length, 2);
});
