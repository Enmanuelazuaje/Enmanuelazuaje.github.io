# Demand Forecast (Kotlin)

Forecasts monthly demand with **Holt's linear exponential smoothing** (level + trend).

- `alpha` and `beta` are tuned automatically by grid search on one-step-ahead error.
- Accuracy is measured honestly: the model is trained without the last 6 months, then scored on them (MAPE).
- The final model is refit on all data to forecast the next 6 months.

```bash
kotlinc src/Forecast.kt -include-runtime -d forecast.jar
java -jar forecast.jar --test
java -jar forecast.jar data/monthly_demand.csv
```

Backtest accuracy on the sample data is about 98 %.
