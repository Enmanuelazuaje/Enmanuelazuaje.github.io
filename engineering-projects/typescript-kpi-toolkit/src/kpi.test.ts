import { test } from "node:test";
import assert from "node:assert/strict";
import {
  cagr,
  formatCurrency,
  formatPct,
  groupBy,
  growthRate,
  marginPct,
  movingAverage,
  percentile,
  summarize,
  type Sale,
} from "./kpi.js";

const close = (a: number, b: number, eps = 1e-9) => assert.ok(Math.abs(a - b) < eps, `${a} != ${b}`);

test("growthRate handles normal and zero base", () => {
  close(growthRate(125, 100)!, 0.25);
  close(growthRate(80, 100)!, -0.2);
  assert.equal(growthRate(10, 0), null);
});

test("cagr doubles over ~7 years at 10%", () => {
  close(cagr(100, 200, 7.272540897341713), 0.1, 1e-9);
  assert.throws(() => cagr(0, 10, 2), RangeError);
});

test("marginPct", () => {
  close(marginPct(1000, 600), 0.4);
  assert.equal(marginPct(0, 10), 0);
});

test("movingAverage pads the warm-up window with null", () => {
  assert.deepEqual(movingAverage([1, 2, 3, 4, 5], 3), [null, null, 2, 3, 4]);
});

test("percentile matches Excel PERCENTILE.INC", () => {
  const xs = [15, 20, 35, 40, 50];
  close(percentile(xs, 0.5), 35);
  close(percentile(xs, 0.4), 29);
  close(percentile(xs, 1), 50);
});

test("groupBy works like SQL GROUP BY", () => {
  const rows = [
    { k: "a", v: 1 },
    { k: "b", v: 5 },
    { k: "a", v: 3 },
  ];
  assert.deepEqual(groupBy(rows, (r) => r.k, (r) => r.v, "sum"), { a: 4, b: 5 });
  assert.deepEqual(groupBy(rows, (r) => r.k, (r) => r.v, "avg"), { a: 2, b: 5 });
  assert.deepEqual(groupBy(rows, (r) => r.k, (r) => r.v, "count"), { a: 2, b: 1 });
});

test("formatters", () => {
  assert.equal(formatCurrency(1234.5), "$1,234.50");
  assert.equal(formatPct(0.256), "+25.6%");
  assert.equal(formatPct(null), "n/a");
});

test("summarize builds dashboard-ready KPIs", () => {
  const sales: Sale[] = [
    { date: "2026-01-05", region: "North", revenue: 1000, cost: 600 },
    { date: "2026-01-20", region: "South", revenue: 500, cost: 300 },
    { date: "2026-02-03", region: "North", revenue: 1800, cost: 900 },
  ];
  const s = summarize(sales);
  assert.equal(s.totalRevenue, 3300);
  close(s.grossMargin, 1500 / 3300);
  assert.deepEqual(s.revenueByRegion, { North: 2800, South: 500 });
  assert.deepEqual(s.revenueByMonth, { "2026-01": 1500, "2026-02": 1800 });
  assert.equal(s.momGrowth["2026-01"], null);
  close(s.momGrowth["2026-02"]!, 0.2);
});
