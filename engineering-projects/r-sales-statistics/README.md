# Sales Statistics (R)

Answers four questions about a year of weekly sales, using base R only:

1. **Does ad spend drive revenue?** Linear regression: revenue returned per extra dollar, R², p-value.
2. **Does the channel matter** once spend is accounted for? Multiple regression.
3. **Do North and South perform differently?** Welch two-sample t-test.
4. **Is there any regional difference?** One-way ANOVA.

Plus a budget what-if: forecast revenue for a planned spend with a 95 % prediction interval.

```bash
Rscript tests/test_stats_functions.R   # tests on data with a known answer
Rscript analysis.R                     # writes outputs/summary.txt and a chart
```
