# Engineering Projects — one data problem per language

[![Engineering projects CI](https://github.com/Enmanuelazuaje/Enmanuelazuaje.github.io/actions/workflows/polyglot_ci.yml/badge.svg)](https://github.com/Enmanuelazuaje/Enmanuelazuaje.github.io/actions/workflows/polyglot_ci.yml)

Eight small, production-style projects. Each one solves a real problem from analytics, BI or finance, and each is
**built and tested automatically on every push** with GitHub Actions.

| Project | Language | Problem it solves | Highlights |
|---|---|---|---|
| [java-data-quality-validator](java-data-quality-validator/) | **Java 17** | Validate a CSV against business rules before it reaches a dashboard | Rule engine with records & lambdas, RFC 4180 CSV parser, 12 tests |
| [typescript-kpi-toolkit](typescript-kpi-toolkit/) | **TypeScript** | Typed KPI maths for a web dashboard | Growth, CAGR, margins, moving averages, Excel-compatible percentiles, SQL-style `groupBy` |
| [go-log-aggregator](go-log-aggregator/) | **Go** | Summarize API access logs fast | Fan-out/fan-in goroutines, p50/p95 latency, 5xx rate, race-detector tested, benchmark |
| [cpp-anomaly-detector](cpp-anomaly-detector/) | **C++17** | Flag spikes and drops in daily business metrics | O(1) rolling statistics, z-score detection on past data only, EWMA trend, CMake + CTest |
| [csharp-financial-kpis](csharp-financial-kpis/) | **C# / .NET 8** | Fractional-CFO style P&L reporting | Gross margin, EBITDA, budget variance, cash runway, break-even, NPV, IRR, xUnit |
| [r-sales-statistics](r-sales-statistics/) | **R** | Is marketing spend paying off? | Linear regression (ROI), channel effect, Welch t-test, ANOVA, prediction intervals |
| [kotlin-demand-forecast](kotlin-demand-forecast/) | **Kotlin** | Forecast next months' demand | Holt's linear smoothing, grid-search tuning, hold-out backtest with MAPE |
| [automation-scripts](automation-scripts/) | **Bash · PowerShell** | Run everything / profile any CSV | One-command test runner, cross-platform CSV profiler with JSON output |

## Run everything locally

```bash
cd engineering-projects
./automation-scripts/run_all_tests.sh
```

Projects whose toolchain is not installed are reported as `SKIP`, never as a failure.

## Design principles

- **Tested, not just written.** Every project ships with tests that check real behaviour, including edge cases
  (empty input, zero division, malformed lines, impossible dates).
- **No heavy dependencies.** Standard libraries first, so each project is easy to read, build and review.
- **Business framing.** Each tool answers a question a manager would ask: *Can I trust this data? Is the
  campaign working? How many months of cash do we have? What will demand look like next quarter?*
- **All data is synthetic** and generated for demonstration.
