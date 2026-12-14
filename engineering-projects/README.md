# Engineering Projects — data, cloud, AI and security

[![Engineering projects CI](https://github.com/Enmanuelazuaje/Enmanuelazuaje.github.io/actions/workflows/polyglot_ci.yml/badge.svg)](https://github.com/Enmanuelazuaje/Enmanuelazuaje.github.io/actions/workflows/polyglot_ci.yml) [![Data, Cloud, AI & Security CI](https://github.com/Enmanuelazuaje/Enmanuelazuaje.github.io/actions/workflows/platform_ci.yml/badge.svg)](https://github.com/Enmanuelazuaje/Enmanuelazuaje.github.io/actions/workflows/platform_ci.yml) [![CodeQL](https://github.com/Enmanuelazuaje/Enmanuelazuaje.github.io/actions/workflows/codeql.yml/badge.svg)](https://github.com/Enmanuelazuaje/Enmanuelazuaje.github.io/actions/workflows/codeql.yml)

Fifteen production-style projects. Each one solves a real problem from analytics, BI or finance, and each is
**built and tested automatically on every push** with GitHub Actions.

| Project | Language | Problem it solves | Highlights |
|---|---|---|---|
| [java-data-quality-validator](java-data-quality-validator/) | **Java 17** | Validate a CSV against business rules before it reaches a dashboard | Rule engine with records & lambdas, RFC 4180 CSV parser, 12 tests |
| [typescript-kpi-toolkit](typescript-kpi-toolkit/) | **TypeScript** | Typed KPI maths for a web dashboard | Growth, CAGR, margins, moving averages, Excel-compatible percentiles, SQL-style `groupBy` |
| [go-log-aggregator](go-log-aggregator/) | **Go · Docker** | Summarize API access logs fast | Multi-stage distroless Docker image, fan-out/fan-in goroutines, p50/p95 latency, 5xx rate, race-detector tested, benchmark |
| [cpp-anomaly-detector](cpp-anomaly-detector/) | **C++17** | Flag spikes and drops in daily business metrics | O(1) rolling statistics, z-score detection on past data only, EWMA trend, CMake + CTest |
| [csharp-financial-kpis](csharp-financial-kpis/) | **C# / .NET 8** | Fractional-CFO style P&L reporting | Gross margin, EBITDA, budget variance, cash runway, break-even, NPV, IRR, xUnit |
| [r-sales-statistics](r-sales-statistics/) | **R** | Is marketing spend paying off? | Linear regression (ROI), channel effect, Welch t-test, ANOVA, prediction intervals |
| [kotlin-demand-forecast](kotlin-demand-forecast/) | **Kotlin** | Forecast next months' demand | Holt's linear smoothing, grid-search tuning, hold-out backtest with MAPE |
| [automation-scripts](automation-scripts/) | **Bash · PowerShell** | Run everything / profile any CSV | One-command test runner, cross-platform CSV profiler with JSON output |
| [databricks-medallion-pipeline](databricks-medallion-pipeline/) | **Databricks · PySpark · Delta** | Orders pipeline bronze → silver → gold | Auto Loader, Delta MERGE, OPTIMIZE ZORDER, Asset Bundle job, PySpark unit tests |
| [gcp-serverless-etl](gcp-serverless-etl/) | **GCP · Cloud Functions · BigQuery · Terraform** | CSV upload → validated rows in BigQuery | Event-driven, quarantine for bad rows, partitioned table, least-privilege IAM as code |
| [power-query-data-cleaning](power-query-data-cleaning/) | **Power Query (M)** | Clean messy Excel / Power BI exports | Folder combine, mixed date & number formats, data-quality flags, DimDate |
| [looker-studio-marketing](looker-studio-marketing/) | **Looker Studio · BigQuery SQL** | GA4 marketing dashboard data model | Sessionization with UNNEST, channel grouping, funnel, calculated fields |
| [ai-text-to-sql](ai-text-to-sql/) | **Python · Claude API** | Ask the database in plain English or Spanish | Structured outputs, 3-layer read-only SQL guardrails, prompt-injection test |
| [security-threat-detector](security-threat-detector/) | **Python · Cybersecurity** | Detect attacks in auth & firewall logs | Brute force, password spraying, impossible travel, port scan → MITRE ATT&CK |
| [rust-secret-scanner](rust-secret-scanner/) | **Rust · Cybersecurity** | Catch leaked keys before they go public | AWS/GitHub/Slack/JWT/private-key rules + entropy, redacted output, scans this repo in CI |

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
- **Secure by default.** CodeQL scans every push, Dependabot keeps dependencies current, a Rust scanner checks
  the repo for leaked secrets, cloud resources use least-privilege identities and block public access.
- **Honest about limits.** Power Query and Looker Studio run only inside their own tools, so those folders hold the
  code and definitions without CI; the Databricks notebook and GCP deployment need cloud accounts, so CI tests
  their logic and validates their configuration instead.
- **All data is synthetic** and generated for demonstration.
