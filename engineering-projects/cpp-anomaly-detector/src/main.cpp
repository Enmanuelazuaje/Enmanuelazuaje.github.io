#include <cstdio>
#include <exception>
#include <string>

#include "anomaly.hpp"

int main(int argc, char** argv) {
    const std::string path = argc > 1 ? argv[1] : "data/daily_orders.csv";
    const std::size_t window = 14;
    const double threshold = 3.5;

    try {
        const auto [dates, orders] = anomaly::read_series(path);
        const auto found = anomaly::detect_zscore(orders, window, threshold);
        const auto trend = anomaly::ewma(orders, 0.2);

        std::printf("Anomaly scan — %s\n", path.c_str());
        std::printf("Points: %zu   window: %zu days   |z| >= %.1f\n\n", orders.size(), window, threshold);
        std::printf("%-12s %10s %10s %8s  %s\n", "date", "actual", "expected", "z", "type");
        for (const auto& a : found) {
            std::printf("%-12s %10.0f %10.0f %8.2f  %s\n", dates[a.index].c_str(), a.value, a.expected, a.z,
                        a.z > 0 ? "SPIKE" : "DROP");
        }
        std::printf("\n%zu anomalies found. Latest EWMA trend: %.0f orders/day\n", found.size(), trend.back());
    } catch (const std::exception& e) {
        std::fprintf(stderr, "error: %s\n", e.what());
        return 1;
    }
    return 0;
}
