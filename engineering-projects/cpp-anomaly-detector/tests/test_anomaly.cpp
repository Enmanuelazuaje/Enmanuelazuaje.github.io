#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <stdexcept>
#include <vector>

#include "anomaly.hpp"

static int passed = 0;

#define CHECK(cond)                                                          \
    do {                                                                     \
        if (!(cond)) {                                                       \
            std::fprintf(stderr, "FAILED line %d: %s\n", __LINE__, #cond);   \
            std::exit(1);                                                    \
        }                                                                    \
        ++passed;                                                            \
    } while (0)

static bool near(double a, double b, double eps = 1e-9) { return std::fabs(a - b) < eps; }

int main() {
    // RollingStats keeps only the last N values.
    anomaly::RollingStats rs(3);
    for (double x : {1.0, 2.0, 3.0, 4.0}) rs.push(x);
    CHECK(rs.ready());
    CHECK(near(rs.mean(), 3.0));
    CHECK(near(rs.stddev(), 1.0));

    bool threw = false;
    try {
        anomaly::RollingStats bad(1);
    } catch (const std::invalid_argument&) {
        threw = true;
    }
    CHECK(threw);

    // A flat-ish series with one spike and one drop.
    std::vector<double> xs;
    for (int i = 0; i < 40; ++i) xs.push_back(100.0 + (i % 2 == 0 ? 2.0 : -2.0));
    xs[25] = 160.0;
    xs[37] = 40.0;  // far enough that the spike has left the 10-point window
    const auto found = anomaly::detect_zscore(xs, 10, 3.5);
    CHECK(found.size() == 2);
    CHECK(found[0].index == 25 && found[0].z > 0);
    CHECK(found[1].index == 37 && found[1].z < 0);

    // Constant series: zero variance must not divide by zero or flag anything.
    CHECK(anomaly::detect_zscore(std::vector<double>(30, 5.0), 10, 3.0).empty());

    // EWMA
    const auto e = anomaly::ewma({10.0, 20.0, 20.0}, 0.5);
    CHECK(near(e[0], 10.0) && near(e[1], 15.0) && near(e[2], 17.5));

    std::printf("All %d checks passed.\n", passed);
    return 0;
}
