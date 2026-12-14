import java.io.File
import kotlin.math.abs
import kotlin.math.roundToInt
import kotlin.system.exitProcess

/**
 * Demand forecasting with Holt's linear exponential smoothing.
 * Parameters (alpha, beta) are tuned automatically by grid search on one-step-ahead error,
 * and accuracy is reported on a hold-out period the model never saw.
 */
data class HoltModel(val alpha: Double, val beta: Double, val level: Double, val trend: Double, val sse: Double) {
    fun forecast(horizon: Int): List<Double> = (1..horizon).map { h -> level + h * trend }
}

fun fitHolt(y: List<Double>, alpha: Double, beta: Double): HoltModel {
    require(y.size >= 3) { "need at least 3 observations" }
    require(alpha in 0.0..1.0 && beta in 0.0..1.0) { "alpha and beta must be in [0, 1]" }
    var level = y[0]
    var trend = y[1] - y[0]
    var sse = 0.0
    for (t in 1 until y.size) {
        val predicted = level + trend
        val err = y[t] - predicted
        sse += err * err
        val prevLevel = level
        level = alpha * y[t] + (1 - alpha) * (level + trend)
        trend = beta * (level - prevLevel) + (1 - beta) * trend
    }
    return HoltModel(alpha, beta, level, trend, sse)
}

fun tuneHolt(y: List<Double>, step: Double = 0.05): HoltModel {
    val points = (1.0 / step).roundToInt()
    val grid = (1..points).map { it * step }
    return grid.flatMap { a -> grid.map { b -> fitHolt(y, a, b) } }.minBy { it.sse }
}

/** Mean absolute percentage error, as a fraction. Skips zero actuals. */
fun mape(actual: List<Double>, predicted: List<Double>): Double {
    require(actual.size == predicted.size) { "series must have the same length" }
    val pairs = actual.zip(predicted).filter { it.first != 0.0 }
    require(pairs.isNotEmpty()) { "no non-zero actuals" }
    return pairs.sumOf { (a, p) -> abs(a - p) / abs(a) } / pairs.size
}

fun readSeries(path: String): Pair<List<String>, List<Double>> {
    val rows = File(path).readLines().drop(1).filter { it.isNotBlank() }.map { it.split(",") }
    return rows.map { it[0] } to rows.map { it[1].trim().toDouble() }
}

fun runReport(path: String) {
    val (months, demand) = readSeries(path)
    val holdout = 6
    val train = demand.dropLast(holdout)
    val test = demand.takeLast(holdout)

    val tuned = tuneHolt(train)
    val backtest = tuned.forecast(holdout)
    val accuracy = 1 - mape(test, backtest)

    val refit = tuneHolt(demand)
    val next = refit.forecast(6)

    println("Demand forecast — $path")
    println("=".repeat(48))
    println("History      : ${demand.size} months (${months.first()} → ${months.last()})")
    println("Tuned params : alpha=%.2f  beta=%.2f".format(tuned.alpha, tuned.beta))
    println("Backtest     : last $holdout months, accuracy %.1f%% (MAPE %.1f%%)".format(accuracy * 100, (1 - accuracy) * 100))
    println()
    println("%-10s %10s %10s".format("month", "actual", "forecast"))
    months.takeLast(holdout).forEachIndexed { i, m ->
        println("%-10s %10.0f %10.0f".format(m, test[i], backtest[i]))
    }
    println()
    println("Next 6 months (model refit on all data):")
    next.forEachIndexed { i, v -> println("  +${i + 1} month : %.0f units".format(v)) }
}

// ---------- tests (run with --test) ----------

private var passed = 0
private fun check(name: String, cond: Boolean) {
    if (!cond) {
        System.err.println("FAILED: $name")
        exitProcess(1)
    }
    passed++
    println("  ok  $name")
}

fun runTests() {
    val line = (0 until 24).map { 100.0 + 5.0 * it }
    val m = fitHolt(line, 0.5, 0.5)
    check("perfect line has zero error", m.sse < 1e-9)
    check("perfect line forecasts exactly", abs(m.forecast(3)[2] - (100.0 + 5.0 * 26)) < 1e-9)

    val noisy = (0 until 36).map { 200.0 + 4.0 * it + if (it % 2 == 0) 6.0 else -6.0 }
    val tuned = tuneHolt(noisy)
    check("grid search beats an arbitrary choice", tuned.sse <= fitHolt(noisy, 0.9, 0.9).sse)
    check("tuned model picks up the upward trend", tuned.trend > 0)

    check("mape of perfect forecast is 0", mape(listOf(10.0, 20.0), listOf(10.0, 20.0)) == 0.0)
    check("mape is 10% when off by 10%", abs(mape(listOf(100.0, 200.0), listOf(110.0, 180.0)) - 0.1) < 1e-12)
    check("mape skips zero actuals", abs(mape(listOf(0.0, 50.0), listOf(5.0, 55.0)) - 0.1) < 1e-12)

    val rejected = runCatching { fitHolt(listOf(1.0, 2.0), 0.5, 0.5) }.isFailure
    check("too-short series is rejected", rejected)

    println("\nAll $passed tests passed.")
}

fun main(args: Array<String>) {
    if (args.firstOrNull() == "--test") runTests() else runReport(args.firstOrNull() ?: "data/monthly_demand.csv")
}
