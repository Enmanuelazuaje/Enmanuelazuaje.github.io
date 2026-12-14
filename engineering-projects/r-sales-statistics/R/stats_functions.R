# Reusable statistical helpers for marketing / sales analysis. Base R only.

load_sales <- function(path) {
  df <- read.csv(path, stringsAsFactors = FALSE)
  required <- c("week", "region", "channel", "ad_spend", "revenue")
  missing <- setdiff(required, names(df))
  if (length(missing) > 0) stop("missing columns: ", paste(missing, collapse = ", "))
  df$region <- factor(df$region)
  df$channel <- factor(df$channel)
  df
}

# Marketing ROI model: revenue = intercept + slope * ad_spend.
# The slope is "extra revenue per extra dollar of ad spend".
spend_model <- function(df) {
  fit <- lm(revenue ~ ad_spend, data = df)
  s <- summary(fit)
  list(
    fit = fit,
    intercept = unname(coef(fit)[1]),
    revenue_per_dollar = unname(coef(fit)[2]),
    r_squared = s$r.squared,
    p_value = s$coefficients["ad_spend", "Pr(>|t|)"]
  )
}

# Does the channel change revenue once ad spend is accounted for?
channel_effect <- function(df) {
  fit <- lm(revenue ~ ad_spend + channel, data = df)
  co <- summary(fit)$coefficients
  row <- grep("^channel", rownames(co))
  list(
    term = rownames(co)[row],
    estimate = unname(co[row, "Estimate"]),
    p_value = unname(co[row, "Pr(>|t|)"])
  )
}

# Two-sample Welch t-test on revenue between two regions.
compare_regions <- function(df, a, b) {
  t <- t.test(df$revenue[df$region == a], df$revenue[df$region == b])
  list(mean_a = unname(t$estimate[1]), mean_b = unname(t$estimate[2]),
       diff = unname(t$estimate[1] - t$estimate[2]), p_value = t$p.value)
}

# One-way ANOVA: is there any difference across all regions?
region_anova <- function(df) {
  a <- summary(aov(revenue ~ region, data = df))[[1]]
  list(f_value = a[["F value"]][1], p_value = a[["Pr(>F)"]][1])
}

# Simple what-if: forecast revenue for a planned spend, with a 95% prediction interval.
forecast_revenue <- function(model, planned_spend) {
  p <- predict(model$fit, newdata = data.frame(ad_spend = planned_spend),
               interval = "prediction", level = 0.95)
  data.frame(ad_spend = planned_spend, forecast = p[, "fit"], lower = p[, "lwr"], upper = p[, "upr"])
}

fmt_p <- function(p) if (p < 0.001) "< 0.001" else sprintf("%.3f", p)
