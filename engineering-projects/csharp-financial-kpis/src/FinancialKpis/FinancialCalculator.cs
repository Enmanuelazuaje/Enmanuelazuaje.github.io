namespace FinancialKpis;

/// <summary>One month of actuals vs. budget, as a fractional-CFO team would track it.</summary>
public sealed record MonthlyResult(
    string Month,
    decimal Revenue,
    decimal Cogs,
    decimal Opex,
    decimal BudgetRevenue);

public sealed record Variance(decimal Amount, decimal? Percent)
{
    public bool Favorable => Amount >= 0;
}

public sealed record PnlSummary(
    decimal Revenue,
    decimal GrossProfit,
    decimal GrossMarginPct,
    decimal Ebitda,
    decimal EbitdaMarginPct,
    Variance RevenueVsBudget);

public static class FinancialCalculator
{
    public static decimal GrossProfit(decimal revenue, decimal cogs) => revenue - cogs;

    /// <summary>Margin as a fraction (0.42 = 42 %). Zero revenue gives 0.</summary>
    public static decimal MarginPct(decimal profit, decimal revenue) =>
        revenue == 0 ? 0 : Math.Round(profit / revenue, 4);

    public static decimal Ebitda(decimal revenue, decimal cogs, decimal opex) => revenue - cogs - opex;

    public static Variance BudgetVariance(decimal actual, decimal budget) =>
        new(actual - budget, budget == 0 ? null : Math.Round((actual - budget) / budget, 4));

    /// <summary>Months of cash left at the average monthly burn. Null when the business is not burning cash.</summary>
    public static decimal? CashRunwayMonths(decimal cash, IEnumerable<decimal> monthlyNetCashFlow)
    {
        var flows = monthlyNetCashFlow.ToList();
        if (flows.Count == 0) throw new ArgumentException("need at least one month", nameof(monthlyNetCashFlow));
        var avgBurn = -flows.Average();
        return avgBurn <= 0 ? null : Math.Round(cash / avgBurn, 1);
    }

    /// <summary>Units needed to cover fixed costs.</summary>
    public static int BreakEvenUnits(decimal fixedCosts, decimal pricePerUnit, decimal variableCostPerUnit)
    {
        var contribution = pricePerUnit - variableCostPerUnit;
        if (contribution <= 0) throw new ArgumentException("price must exceed variable cost");
        return (int)Math.Ceiling(fixedCosts / contribution);
    }

    /// <summary>Net present value; cashFlows[0] happens today (usually the negative investment).</summary>
    public static double Npv(double rate, IReadOnlyList<double> cashFlows)
    {
        double npv = 0;
        for (var t = 0; t < cashFlows.Count; t++) npv += cashFlows[t] / Math.Pow(1 + rate, t);
        return npv;
    }

    /// <summary>Internal rate of return by bisection — robust where Newton's method can diverge.</summary>
    public static double Irr(IReadOnlyList<double> cashFlows, double low = -0.99, double high = 10.0, double tol = 1e-12)
    {
        double fLow = Npv(low, cashFlows), fHigh = Npv(high, cashFlows);
        if (fLow * fHigh > 0) throw new ArgumentException("IRR is not bracketed: cash flows need a sign change");
        for (var i = 0; i < 300; i++)
        {
            var mid = (low + high) / 2;
            var fMid = Npv(mid, cashFlows);
            if (Math.Abs(fMid) < tol || (high - low) / 2 < tol) return mid;
            if (fLow * fMid < 0) { high = mid; } else { low = mid; fLow = fMid; }
        }
        return (low + high) / 2;
    }

    /// <summary>Rolls a set of months into one P&amp;L summary for a leadership report.</summary>
    public static PnlSummary Summarize(IEnumerable<MonthlyResult> months)
    {
        var list = months.ToList();
        var revenue = list.Sum(m => m.Revenue);
        var cogs = list.Sum(m => m.Cogs);
        var opex = list.Sum(m => m.Opex);
        var budget = list.Sum(m => m.BudgetRevenue);
        var gross = GrossProfit(revenue, cogs);
        var ebitda = Ebitda(revenue, cogs, opex);
        return new PnlSummary(
            revenue,
            gross,
            MarginPct(gross, revenue),
            ebitda,
            MarginPct(ebitda, revenue),
            BudgetVariance(revenue, budget));
    }
}
