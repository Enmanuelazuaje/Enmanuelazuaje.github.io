#pragma once
// Streaming anomaly detection for business time series (orders, revenue, latency...).
// Header-only, C++17, no dependencies.

#include <cmath>
#include <cstddef>
#include <deque>
#include <fstream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace anomaly {

// Rolling mean / standard deviation over the last `window` values in O(1) per update.
class RollingStats {
public:
    explicit RollingStats(std::size_t window) : window_(window) {
        if (window < 2) throw std::invalid_argument("window must be >= 2");
    }

    void push(double x) {
        buf_.push_back(x);
        sum_ += x;
        sum_sq_ += x * x;
        if (buf_.size() > window_) {
            const double old = buf_.front();
            buf_.pop_front();
            sum_ -= old;
            sum_sq_ -= old * old;
        }
    }

    bool ready() const { return buf_.size() == window_; }
    std::size_t size() const { return buf_.size(); }
    double mean() const { return buf_.empty() ? 0.0 : sum_ / static_cast<double>(buf_.size()); }

    // Sample standard deviation (n - 1).
    double stddev() const {
        const auto n = static_cast<double>(buf_.size());
        if (n < 2) return 0.0;
        const double var = (sum_sq_ - sum_ * sum_ / n) / (n - 1.0);
        return var > 0.0 ? std::sqrt(var) : 0.0;
    }

private:
    std::size_t window_;
    std::deque<double> buf_;
    double sum_ = 0.0;
    double sum_sq_ = 0.0;
};

struct Anomaly {
    std::size_t index;
    double value;
    double expected;  // rolling mean before this point
    double z;         // signed z-score
};

// Flags points whose z-score against the *previous* `window` points exceeds `threshold`.
// Using only past data means a spike cannot hide itself by inflating its own baseline.
inline std::vector<Anomaly> detect_zscore(const std::vector<double>& xs, std::size_t window,
                                          double threshold) {
    std::vector<Anomaly> out;
    RollingStats stats(window);
    for (std::size_t i = 0; i < xs.size(); ++i) {
        if (stats.ready()) {
            const double sd = stats.stddev();
            if (sd > 0.0) {
                const double z = (xs[i] - stats.mean()) / sd;
                if (std::fabs(z) >= threshold) out.push_back({i, xs[i], stats.mean(), z});
            }
        }
        stats.push(xs[i]);
    }
    return out;
}

// Exponentially weighted moving average — a smoothed trend line.
inline std::vector<double> ewma(const std::vector<double>& xs, double alpha) {
    if (alpha <= 0.0 || alpha > 1.0) throw std::invalid_argument("alpha must be in (0, 1]");
    std::vector<double> out;
    out.reserve(xs.size());
    for (std::size_t i = 0; i < xs.size(); ++i) {
        out.push_back(i == 0 ? xs[0] : alpha * xs[i] + (1.0 - alpha) * out.back());
    }
    return out;
}

// Reads a two-column CSV (label,value) with a header row.
inline std::pair<std::vector<std::string>, std::vector<double>> read_series(const std::string& path) {
    std::ifstream in(path);
    if (!in) throw std::runtime_error("cannot open " + path);
    std::vector<std::string> labels;
    std::vector<double> values;
    std::string line;
    std::getline(in, line);  // header
    while (std::getline(in, line)) {
        if (line.empty()) continue;
        const auto comma = line.find(',');
        if (comma == std::string::npos) continue;
        labels.push_back(line.substr(0, comma));
        values.push_back(std::stod(line.substr(comma + 1)));
    }
    return {labels, values};
}

}  // namespace anomaly
