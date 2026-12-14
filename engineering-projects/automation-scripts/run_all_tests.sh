#!/usr/bin/env bash
# Runs the test suite of every project in engineering-projects/.
# Projects whose toolchain is not installed are skipped, not failed.
# Usage: ./automation-scripts/run_all_tests.sh   (from engineering-projects/)

set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
declare -a NAMES=() RESULTS=()
FAILED=0

have() { command -v "$1" >/dev/null 2>&1; }

run() {
  local name="$1" dir="$2" tool="$3"
  shift 3
  if ! have "$tool"; then
    NAMES+=("$name"); RESULTS+=("SKIP  ($tool not installed)")
    return
  fi
  printf '\n▶ %s\n' "$name"
  if (cd "$ROOT/$dir" && "$@"); then
    NAMES+=("$name"); RESULTS+=("PASS")
  else
    NAMES+=("$name"); RESULTS+=("FAIL"); FAILED=$((FAILED + 1))
  fi
}

run "Java  · data-quality-validator" java-data-quality-validator javac \
  bash -c 'javac -d out src/*.java && java -cp out DataQualityValidatorTest'

run "TS    · kpi-toolkit" typescript-kpi-toolkit npm \
  bash -c 'npm ci --silent && npm test --silent'

run "Go    · log-aggregator" go-log-aggregator go \
  go test -race ./...

run "C++   · anomaly-detector" cpp-anomaly-detector g++ \
  bash -c 'g++ -std=c++17 -Wall -Wextra -Iinclude tests/test_anomaly.cpp -o test_anomaly && ./test_anomaly'

run "C#    · financial-kpis" csharp-financial-kpis dotnet \
  dotnet test tests/FinancialKpis.Tests --nologo -v quiet

run "R     · sales-statistics" r-sales-statistics Rscript \
  Rscript tests/test_stats_functions.R

run "Kotlin· demand-forecast" kotlin-demand-forecast kotlinc \
  bash -c 'kotlinc src/Forecast.kt -include-runtime -d forecast.jar 2>/dev/null && java -jar forecast.jar --test'

run "PS    · data-profiler" automation-scripts pwsh \
  pwsh -NoProfile -File tests/Test-DataProfile.ps1

printf '\n%s\n' "================ SUMMARY ================"
for i in "${!NAMES[@]}"; do
  printf '  %-34s %s\n' "${NAMES[$i]}" "${RESULTS[$i]}"
done
printf '%s\n' "========================================="

if [ "$FAILED" -gt 0 ]; then
  echo "$FAILED project(s) failed." >&2
  exit 1
fi
echo "All available test suites passed."
