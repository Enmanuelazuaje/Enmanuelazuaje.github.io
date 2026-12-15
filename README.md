# Enmanuel Azuaje — Portfolio

> Bilingual **BI Developer & Data Analyst**. From the bridge of a ship to the helm of data.
> Power BI · DAX · SQL · Python · JavaScript

A self-contained portfolio plus **thirteen** interactive builds — **no frameworks, no build step, no dependencies**. Everything runs from a single HTML file each, so it deploys to GitHub Pages with one click.

## 🌊 Live pages

| Page | What it is |
|------|------------|
| **`index.html`** | The portfolio — about, skills, experience timeline, featured work, contact. |
| **`dashboard.html`** | *Port Analytics* — interactive maritime-logistics dashboard. KPI cards, animated SVG charts, filters and a sortable table, built from scratch in vanilla JS & SVG. |
| **`flow.html`** | *Currents* — a generative flow-field art piece. Thousands of particles drift through a value-noise field and react to your cursor. Adjustable, with PNG export. |
| **`orbital.html`** | *Orbital* — a 3D data globe with a hand-written perspective projection, glowing relay nodes and packet arcs. Drag to rotate, scroll to zoom. |
| **`nexus.html`** | *Nexus* — a sci-fi telemetry deck: live oscilloscope, radar sweep, subsystem gauges, streaming event log and network waveforms, animated on canvas. |
| **`forja.html`** | *Forja* — an interactive gym coach. Tap a muscle on the body map for targeted exercises with form cues, switch training goals, follow a weekly split and run the built-in rest timer. |
| **`querio.html`** | *Querio* — a SQL console with a query engine written from scratch (SELECT, WHERE, AND/OR, GROUP BY, aggregates, ORDER BY, LIMIT) running entirely in the browser, with a visual ER schema. |
| **`lumen.html`** | *Lumen* — a compact design system: color tokens, type scale and a component library that re-themes live between light and dark using CSS custom properties and `color-mix`. |
| **`kinetic.html`** | *Kinetic* — a motion study: kinetic typography marquees, staggered scroll reveals, an easing lab and cursor-tracked micro-interactions. |
| **`nimbus.html`** | *Nimbus* — a polished SaaS landing page: animated hero, product mockup with a chart reveal, features, pricing and CTA. |
| **`relay.html`** | *Relay* — a REST API explorer running against a mock backend: endpoint list, methods, status codes and syntax-highlighted JSON responses. |
| **`arcade.html`** | *Arcade* — a playable neon brick-breaker game on canvas: paddle physics, particles, levels, lives and score. Mouse, keyboard or touch. |
| **`insight.html`** | *Insight* — an interactive k-means clustering visualizer. Add points, step through the algorithm or run to convergence, and watch the centroids settle. |
| **`axiom.html`** | *Axiom* — a data & math lab: parses raw SQL dumps / CSV / JSON into live tables, queries them with a hand-written SQL engine, solves equations (exact linear/quadratic roots, numeric roots, Gaussian-eliminated linear systems) and auto-profiles any dataset with correlations, distributions and plain-English insights. |

## 🧭 Business Analysis: Dynamics 365 Customer Service

| Folder | What it shows |
|--------|---------------|
| [`d365-case-management-blueprint`](business-analysis/d365-case-management-blueprint/) | BRD, functional spec (record creation rules, BPF, queues & routing rules, SLAs, entitlements, knowledge, Copilot), Dataverse data model, operational manual |
| [`case-routing-sla-engine`](business-analysis/case-routing-sla-engine/) | Routing / SLA (business hours, pause) / entitlement rules as a tested model: 17 acceptance tests in CI + SLA-impact simulation for workshops |
| [`cs-agile-delivery-kit`](business-analysis/cs-agile-delivery-kit/) | Workshop kit, backlog with Gherkin + traceability to tests, sprint plan, DoR/DoD, AI-assisted BA workflow |

## 📈 Data & Analytics Engineering projects

| Folder | Stack | What it shows |
|--------|-------|---------------|
| [`excel-data-analysis/`](excel-data-analysis/) | Excel, Python (openpyxl) | Retail analytics workbook generated and verified by code |
| [`python-data-analysis/`](python-data-analysis/) | Python, pandas, matplotlib, seaborn, plotly | Messy-data cleaning plus a five-chart visual story |
| [`sql-data-analysis/`](sql-data-analysis/) | SQL, Python | Monthly revenue, cohort retention, RFM, Pareto and discount-leakage analysis |
| [`recruiting-analytics/1_Tableau_Recruiting_Dashboard`](recruiting-analytics/1_Tableau_Recruiting_Dashboard/) | Tableau Public | Sales, vacancies and marketing performance dashboard |
| [`recruiting-analytics/2_BigQuery_SQL_Analytics`](recruiting-analytics/2_BigQuery_SQL_Analytics/) | BigQuery (GCP) | CTEs, window functions, data-quality and reconciliation checks |
| [`recruiting-analytics/3_n8n_ETL_Pipeline`](recruiting-analytics/3_n8n_ETL_Pipeline/) | n8n, JavaScript | Scheduled ETL with cleaning, validation and a data-quality report |
| [`recruiting-analytics/4_Snowflake_Migration`](recruiting-analytics/4_Snowflake_Migration/) | Snowflake | BigQuery → Snowflake port with automated parity QA |
| [`recruiting-analytics/5_dbt_Analytics_Engineering`](recruiting-analytics/5_dbt_Analytics_Engineering/) | dbt, DuckDB, GitHub Actions | Layered models, business-rule tests, CI on every PR |
| [`recruiting-analytics/6_FastAPI_Recruiting_Service`](recruiting-analytics/6_FastAPI_Recruiting_Service/) | FastAPI, pytest | REST service with tests and CI |
| [`recruiting-analytics/7_Django_Recruiting_Service`](recruiting-analytics/7_Django_Recruiting_Service/) | Django REST, pytest | Same domain as a Django service, with migrations check and CI |

## 🧰 Engineering projects — 9 languages, cloud, AI & security, tested in CI

[![Engineering projects CI](https://github.com/Enmanuelazuaje/Enmanuelazuaje.github.io/actions/workflows/polyglot_ci.yml/badge.svg)](https://github.com/Enmanuelazuaje/Enmanuelazuaje.github.io/actions/workflows/polyglot_ci.yml) [![Data, Cloud, AI & Security CI](https://github.com/Enmanuelazuaje/Enmanuelazuaje.github.io/actions/workflows/platform_ci.yml/badge.svg)](https://github.com/Enmanuelazuaje/Enmanuelazuaje.github.io/actions/workflows/platform_ci.yml) [![CodeQL](https://github.com/Enmanuelazuaje/Enmanuelazuaje.github.io/actions/workflows/codeql.yml/badge.svg)](https://github.com/Enmanuelazuaje/Enmanuelazuaje.github.io/actions/workflows/codeql.yml)

| Folder | Language | What it does |
|--------|----------|--------------|
| [`java-data-quality-validator`](engineering-projects/java-data-quality-validator/) | Java | Rule-based CSV data-quality checks with a pass-rate report |
| [`typescript-kpi-toolkit`](engineering-projects/typescript-kpi-toolkit/) | TypeScript | Typed KPI functions for dashboards (growth, CAGR, margins, percentiles, GROUP BY) |
| [`go-log-aggregator`](engineering-projects/go-log-aggregator/) | Go · Docker | Concurrent access-log analysis: p95 latency, error rate, top endpoints |
| [`cpp-anomaly-detector`](engineering-projects/cpp-anomaly-detector/) | C++ | Spike/drop detection on business time series with O(1) rolling stats |
| [`csharp-financial-kpis`](engineering-projects/csharp-financial-kpis/) | C# | P&L, EBITDA, budget variance, cash runway, NPV and IRR |
| [`r-sales-statistics`](engineering-projects/r-sales-statistics/) | R | Marketing ROI regression, t-test, ANOVA, prediction intervals |
| [`kotlin-demand-forecast`](engineering-projects/kotlin-demand-forecast/) | Kotlin | Holt forecasting with auto-tuning and hold-out backtest |
| [`automation-scripts`](engineering-projects/automation-scripts/) | Bash · PowerShell | One-command test runner and a cross-platform CSV profiler |
| [`databricks-medallion-pipeline`](engineering-projects/databricks-medallion-pipeline/) | Databricks · PySpark · Delta | Orders pipeline bronze → silver → gold |
| [`gcp-serverless-etl`](engineering-projects/gcp-serverless-etl/) | GCP · Cloud Functions · BigQuery · Terraform | CSV upload → validated rows in BigQuery |
| [`power-query-data-cleaning`](engineering-projects/power-query-data-cleaning/) | Power Query (M) | Clean messy Excel / Power BI exports |
| [`looker-studio-marketing`](engineering-projects/looker-studio-marketing/) | Looker Studio · BigQuery SQL | GA4 marketing dashboard data model |
| [`ai-text-to-sql`](engineering-projects/ai-text-to-sql/) | Python · Claude API | Ask the database in plain English or Spanish |
| [`security-threat-detector`](engineering-projects/security-threat-detector/) | Python · Cybersecurity | Detect attacks in auth & firewall logs |
| [`rust-secret-scanner`](engineering-projects/rust-secret-scanner/) | Rust · Cybersecurity | Catch leaked keys before they go public |

## 🛠 Tech

- Plain **HTML / CSS / JavaScript** — zero libraries.
- Charts hand-built with the **SVG** and **Canvas** APIs.
- Flow field uses a **value-noise** implementation written from scratch.
- Responsive, keyboard-accessible, and respects `prefers-reduced-motion`.

## 📊 A note on the data

The dashboard uses **synthetic, randomly generated data** for demonstration. It regenerates on every reload to show the charts and interactions working live — it does not represent any real organization.

---

© 2026 Enmanuel Azuaje · [LinkedIn](https://www.linkedin.com/in/enmanuel-azuaje-515a87307)
