# Run from the project folder:  Rscript tests/test_stats_functions.R
source("R/stats_functions.R")

passed <- 0
check <- function(name, cond) {
  if (!isTRUE(cond)) stop("FAILED: ", name)
  passed <<- passed + 1
  cat("  ok ", name, "\n")
}

# Synthetic data with a known answer: revenue = 1000 + 3 * spend, Retail +500.
set.seed(1)
n <- 200
known <- data.frame(
  week = rep(1:50, 4),
  region = factor(rep(c("A", "B"), each = 100)),
  channel = factor(rep(c("Online", "Retail"), times = 100)),
  ad_spend = runif(n, 500, 5000)
)
known$revenue <- 1000 + 3 * known$ad_spend + ifelse(known$channel == "Retail", 500, 0) +
  ifelse(known$region == "B", 2000, 0) + rnorm(n, 0, 50)

m <- spend_model(known)
check("slope recovers ~3 revenue per dollar", abs(m$revenue_per_dollar - 3) < 0.3)
check("spend is significant", m$p_value < 0.001)

ch <- channel_effect(known)
check("channel term is Retail", ch$term == "channelRetail")
check("retail uplift recovers ~500", abs(ch$estimate - 500) < 450)

cmp <- compare_regions(known, "B", "A")
check("region B earns more than A", cmp$diff > 0 && cmp$p_value < 0.05)

av <- region_anova(known)
check("ANOVA detects the regional gap", av$p_value < 0.05)

fc <- forecast_revenue(m, c(1000, 3000))
check("forecast increases with spend", fc$forecast[2] > fc$forecast[1])
check("prediction interval contains the forecast", all(fc$lower < fc$forecast & fc$forecast < fc$upper))

bad <- tryCatch({
  tmp <- tempfile(fileext = ".csv")
  write.csv(data.frame(week = 1, revenue = 2), tmp, row.names = FALSE)
  load_sales(tmp)
  FALSE
}, error = function(e) TRUE)
check("load_sales rejects missing columns", bad)

check("p-value formatting", fmt_p(0.0001) == "< 0.001" && fmt_p(0.25) == "0.250")

# The real dataset loads and has the expected shape.
real <- load_sales("data/weekly_sales.csv")
check("real dataset has 312 rows", nrow(real) == 312)

cat(sprintf("\nAll %d tests passed.\n", passed))
