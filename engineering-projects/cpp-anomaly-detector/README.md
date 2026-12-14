# Time-Series Anomaly Detector (C++17)

Finds spikes and drops in daily business metrics such as orders, revenue or latency.

- `RollingStats` keeps mean and standard deviation of the last *N* points in **O(1)** per update.
- `detect_zscore` compares each point only against the **previous** window, so a spike cannot hide itself
  by inflating its own baseline.
- `ewma` gives a smoothed trend line.

```bash
cmake -S . -B build && cmake --build build
ctest --test-dir build --output-on-failure
./build/anomaly_detector data/daily_orders.csv
```

The sample data has weekly seasonality plus three injected incidents. The detector reports exactly those three.
Header-only library in `include/anomaly.hpp`, no dependencies.
