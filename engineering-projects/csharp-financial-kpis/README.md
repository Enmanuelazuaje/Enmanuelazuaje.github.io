# Financial KPIs (C# / .NET 8)

The calculations a fractional-CFO team runs every month, as a tested class library.

| Method | Use |
|---|---|
| `GrossProfit`, `MarginPct`, `Ebitda` | P&L lines and margins |
| `BudgetVariance` | Actual vs budget, amount and %, favorable or not |
| `CashRunwayMonths` | Months of cash left at the average burn |
| `BreakEvenUnits` | Units needed to cover fixed costs |
| `Npv`, `Irr` | Investment appraisal (IRR by bisection, robust where Newton's method diverges) |
| `Summarize` | Rolls monthly results into one quarter summary for leadership |

Money uses `decimal` (no floating-point rounding errors); NPV/IRR use `double`.

```bash
dotnet test tests/FinancialKpis.Tests
```
