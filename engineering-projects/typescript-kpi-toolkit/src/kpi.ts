/**
 * Typed KPI toolkit for dashboards and reporting layers.
 * Pure functions, no dependencies — safe to use in a browser or in Node.
 */

export interface Sale {
  date: string; // ISO yyyy-mm-dd
  region: string;
  revenue: number;
  cost: number;
}

export type Aggregation = "sum" | "avg" | "min" | "max" | "count";

const round = (n: number, digits = 2): number => {
  const f = 10 ** digits;
  return Math.round(n * f) / f;
};

/** Period-over-period growth, e.g. 0.25 = +25 %. Null when the base is zero. */
export function growthRate(current: number, previous: number): number | null {
  if (previous === 0) return null;
  return (current - previous) / Math.abs(previous);
}

/** Compound annual growth rate between two values over `years`. */
export function cagr(start: number, end: number, years: number): number {
  if (start <= 0 || years <= 0) throw new RangeError("start and years must be > 0");
  return (end / start) ** (1 / years) - 1;
}

/** Gross margin as a fraction of revenue. */
export function marginPct(revenue: number, cost: number): number {
  if (revenue === 0) return 0;
  return (revenue - cost) / revenue;
}

/** Trailing moving average; the first `window - 1` points are null. */
export function movingAverage(values: readonly number[], window: number): (number | null)[] {
  if (window < 1) throw new RangeError("window must be >= 1");
  const out: (number | null)[] = [];
  let sum = 0;
  values.forEach((v, i) => {
    sum += v;
    if (i >= window) sum -= values[i - window];
    out.push(i >= window - 1 ? sum / window : null);
  });
  return out;
}

/** Percentile with linear interpolation (same method as Excel PERCENTILE.INC). */
export function percentile(values: readonly number[], p: number): number {
  if (values.length === 0) throw new RangeError("empty input");
  if (p < 0 || p > 1) throw new RangeError("p must be in [0, 1]");
  const sorted = [...values].sort((a, b) => a - b);
  const rank = p * (sorted.length - 1);
  const lo = Math.floor(rank);
  const hi = Math.ceil(rank);
  return sorted[lo] + (sorted[hi] - sorted[lo]) * (rank - lo);
}

function aggregate(values: number[], how: Aggregation): number {
  switch (how) {
    case "sum":
      return values.reduce((a, b) => a + b, 0);
    case "avg":
      return values.length ? values.reduce((a, b) => a + b, 0) / values.length : 0;
    case "min":
      return Math.min(...values);
    case "max":
      return Math.max(...values);
    case "count":
      return values.length;
  }
}

/** SQL-style GROUP BY: group rows by a key and aggregate a numeric field. */
export function groupBy<T>(
  rows: readonly T[],
  key: (row: T) => string,
  value: (row: T) => number,
  how: Aggregation = "sum",
): Record<string, number> {
  const buckets = new Map<string, number[]>();
  for (const row of rows) {
    const k = key(row);
    const list = buckets.get(k) ?? [];
    list.push(value(row));
    buckets.set(k, list);
  }
  const result: Record<string, number> = {};
  for (const [k, list] of buckets) result[k] = round(aggregate(list, how));
  return result;
}

/** Month key (yyyy-mm) from an ISO date. */
export const monthOf = (isoDate: string): string => isoDate.slice(0, 7);

export function formatCurrency(n: number, currency = "USD", locale = "en-US"): string {
  return new Intl.NumberFormat(locale, { style: "currency", currency }).format(n);
}

export function formatPct(fraction: number | null, digits = 1): string {
  if (fraction === null) return "n/a";
  const sign = fraction > 0 ? "+" : "";
  return `${sign}${(fraction * 100).toFixed(digits)}%`;
}

export interface KpiSummary {
  totalRevenue: number;
  totalCost: number;
  grossMargin: number;
  revenueByRegion: Record<string, number>;
  revenueByMonth: Record<string, number>;
  momGrowth: Record<string, number | null>;
}

/** One-call summary used to feed a dashboard's KPI cards. */
export function summarize(sales: readonly Sale[]): KpiSummary {
  const totalRevenue = round(sales.reduce((a, s) => a + s.revenue, 0));
  const totalCost = round(sales.reduce((a, s) => a + s.cost, 0));
  const revenueByMonth = groupBy(sales, (s) => monthOf(s.date), (s) => s.revenue);
  const months = Object.keys(revenueByMonth).sort();
  const momGrowth: Record<string, number | null> = {};
  months.forEach((m, i) => {
    momGrowth[m] = i === 0 ? null : growthRate(revenueByMonth[m], revenueByMonth[months[i - 1]]);
  });
  return {
    totalRevenue,
    totalCost,
    grossMargin: marginPct(totalRevenue, totalCost),
    revenueByRegion: groupBy(sales, (s) => s.region, (s) => s.revenue),
    revenueByMonth,
    momGrowth,
  };
}
