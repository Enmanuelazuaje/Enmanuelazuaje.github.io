# Weekly sales analysis: ad-spend ROI, channel effect, regional differences.
# Run from this folder:  Rscript analysis.R

source("R/stats_functions.R")

df <- load_sales("data/weekly_sales.csv")
dir.create("outputs", showWarnings = FALSE)

model <- spend_model(df)
channel <- channel_effect(df)
north_south <- compare_regions(df, "North", "South")
anova <- region_anova(df)
plan <- forecast_revenue(model, c(1000, 2500, 4000))

report <- c(
  "WEEKLY SALES — STATISTICAL SUMMARY",
  strrep("=", 44),
  sprintf("Observations          : %d (52 weeks x 3 regions x 2 channels)", nrow(df)),
  "",
  "1) Ad spend -> revenue (linear regression)",
  sprintf("   Each extra $1 of ad spend returns : $%.2f", model$revenue_per_dollar),
  sprintf("   R-squared                         : %.3f", model$r_squared),
  sprintf("   p-value                           : %s", fmt_p(model$p_value)),
  "",
  "2) Channel effect, controlling for spend",
  sprintf("   %s vs Online : %+.0f per week (p %s)", channel$term, channel$estimate, fmt_p(channel$p_value)),
  "",
  "3) North vs South (Welch t-test)",
  sprintf("   Mean revenue North %.0f vs South %.0f -> diff %+.0f (p %s)",
          north_south$mean_a, north_south$mean_b, north_south$diff, fmt_p(north_south$p_value)),
  "",
  "4) Any difference across regions? (one-way ANOVA)",
  sprintf("   F = %.2f, p %s", anova$f_value, fmt_p(anova$p_value)),
  "",
  "5) Budget what-if (95% prediction interval)",
  sprintf("   Spend $%5.0f -> revenue %6.0f  [%6.0f, %6.0f]",
          plan$ad_spend, plan$forecast, plan$lower, plan$upper)
)
writeLines(report, "outputs/summary.txt")
cat(report, sep = "\n")

png("outputs/spend_vs_revenue.png", width = 900, height = 600, res = 110,
    type = if (capabilities("cairo")) "cairo" else getOption("bitmapType"))
cols <- c(North = "#2563A8", South = "#E07A2F", Central = "#2A9D8F")
plot(df$ad_spend, df$revenue, pch = 19, col = adjustcolor(cols[as.character(df$region)], 0.7),
     xlab = "Weekly ad spend (USD)", ylab = "Weekly revenue (USD)",
     main = "Ad spend vs revenue by region")
abline(model$fit, lwd = 2)
legend("topleft", legend = names(cols), col = cols, pch = 19, bty = "n")
invisible(dev.off())
cat("\nSaved outputs/summary.txt and outputs/spend_vs_revenue.png\n")
