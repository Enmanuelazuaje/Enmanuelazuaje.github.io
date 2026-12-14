using FinancialKpis;
using Xunit;

namespace FinancialKpis.Tests;

public class FinancialCalculatorTests
{
    [Fact]
    public void GrossMargin_IsProfitOverRevenue()
    {
        var gp = FinancialCalculator.GrossProfit(10_000m, 6_000m);
        Assert.Equal(4_000m, gp);
        Assert.Equal(0.4m, FinancialCalculator.MarginPct(gp, 10_000m));
        Assert.Equal(0m, FinancialCalculator.MarginPct(100m, 0m));
    }

    [Theory]
    [InlineData("1200", "1000", "200", "0.2")]
    [InlineData("800", "1000", "-200", "-0.2")]
    public void BudgetVariance_SignAndPercent(string actual, string budget, string amount, string pct)
    {
        var inv = System.Globalization.CultureInfo.InvariantCulture;
        var v = FinancialCalculator.BudgetVariance(decimal.Parse(actual, inv), decimal.Parse(budget, inv));
        Assert.Equal(decimal.Parse(amount, inv), v.Amount);
        Assert.Equal(decimal.Parse(pct, inv), v.Percent);
        Assert.Equal(v.Amount >= 0, v.Favorable);
    }

    [Fact]
    public void BudgetVariance_ZeroBudgetHasNoPercent() =>
        Assert.Null(FinancialCalculator.BudgetVariance(500m, 0m).Percent);

    [Fact]
    public void CashRunway_UsesAverageBurn()
    {
        Assert.Equal(12.0m, FinancialCalculator.CashRunwayMonths(120_000m, new[] { -8_000m, -12_000m }));
        Assert.Null(FinancialCalculator.CashRunwayMonths(50_000m, new[] { 2_000m, 1_000m }));
        Assert.Throws<ArgumentException>(() => FinancialCalculator.CashRunwayMonths(1m, Array.Empty<decimal>()));
    }

    [Fact]
    public void BreakEven_RoundsUpToWholeUnits()
    {
        Assert.Equal(334, FinancialCalculator.BreakEvenUnits(10_000m, 50m, 20m));
        Assert.Throws<ArgumentException>(() => FinancialCalculator.BreakEvenUnits(100m, 10m, 10m));
    }

    [Fact]
    public void Npv_MatchesHandCalculation()
    {
        var npv = FinancialCalculator.Npv(0.10, new[] { -1000.0, 500.0, 500.0, 500.0 });
        Assert.Equal(243.43, npv, 2);
    }

    [Fact]
    public void Irr_MakesNpvZero()
    {
        var flows = new[] { -1000.0, 300.0, 400.0, 500.0 };
        var irr = FinancialCalculator.Irr(flows);
        Assert.Equal(0.0889633947, irr, 6);
        Assert.Equal(0.0, FinancialCalculator.Npv(irr, flows), 4);
    }

    [Fact]
    public void Irr_RequiresSignChange() =>
        Assert.Throws<ArgumentException>(() => FinancialCalculator.Irr(new[] { 100.0, 100.0 }));

    [Fact]
    public void Summarize_RollsUpTheQuarter()
    {
        var q1 = new[]
        {
            new MonthlyResult("2026-01", 50_000m, 20_000m, 18_000m, 48_000m),
            new MonthlyResult("2026-02", 55_000m, 22_000m, 18_500m, 52_000m),
            new MonthlyResult("2026-03", 45_000m, 19_000m, 19_000m, 50_000m),
        };
        var s = FinancialCalculator.Summarize(q1);

        Assert.Equal(150_000m, s.Revenue);
        Assert.Equal(89_000m, s.GrossProfit);
        Assert.Equal(0.5933m, s.GrossMarginPct);
        Assert.Equal(33_500m, s.Ebitda);
        Assert.Equal(0.2233m, s.EbitdaMarginPct);
        Assert.Equal(0m, s.RevenueVsBudget.Amount);
        Assert.Equal(0m, s.RevenueVsBudget.Percent);
    }
}
