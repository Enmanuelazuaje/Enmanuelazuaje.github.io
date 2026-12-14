# Concurrent Log Aggregator (Go)

Reads API access logs and reports traffic per endpoint, 5xx error rate and p50 / p95 / max latency.

Parsing runs on a pool of goroutines (fan-out / fan-in through channels), so it scales with CPU cores.
A test proves the result is identical with 1, 2, 4 or 16 workers, and the suite runs under Go's race detector.

```bash
go test -race -v ./...
go test -bench . -benchmem          # 100k lines
go run . -file data/access.log -workers 8
```

Malformed lines (for example a corrupted line after log rotation) are counted and skipped, never fatal.
