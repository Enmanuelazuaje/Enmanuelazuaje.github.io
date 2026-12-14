package main

import (
	"fmt"
	"testing"
	"time"
)

func TestParseLine(t *testing.T) {
	e, err := ParseLine("2026-03-01T10:00:00Z GET /api/orders 200 123ms")
	if err != nil {
		t.Fatal(err)
	}
	if e.Method != "GET" || e.Path != "/api/orders" || e.Status != 200 || e.Duration != 123*time.Millisecond {
		t.Fatalf("unexpected entry: %+v", e)
	}
}

func TestParseLineRejectsBadInput(t *testing.T) {
	bad := []string{
		"",
		"not a log line",
		"2026-03-01T10:00:00Z GET /x abc 10ms",
		"2026-03-01T10:00:00Z GET /x 999 10ms",
		"yesterday GET /x 200 10ms",
		"2026-03-01T10:00:00Z GET /x 200 fast",
	}
	for _, l := range bad {
		if _, err := ParseLine(l); err == nil {
			t.Errorf("expected error for %q", l)
		}
	}
}

func TestAggregate(t *testing.T) {
	lines := []string{
		"2026-03-01T10:00:00Z GET /a 200 10ms",
		"2026-03-01T10:00:01Z GET /a 200 20ms",
		"2026-03-01T10:00:02Z POST /b 500 30ms",
		"2026-03-01T10:00:03Z GET /a 404 40ms",
		"garbage",
	}
	s := Aggregate(lines, 3)
	if s.Total != 4 || s.Malformed != 1 {
		t.Fatalf("total=%d malformed=%d", s.Total, s.Malformed)
	}
	if s.ByPath["/a"] != 3 || s.ByPath["/b"] != 1 {
		t.Fatalf("byPath=%v", s.ByPath)
	}
	if s.ErrorRate != 0.25 {
		t.Fatalf("error rate=%v", s.ErrorRate)
	}
	if s.P50 != 20*time.Millisecond || s.Mx != 40*time.Millisecond {
		t.Fatalf("p50=%v max=%v", s.P50, s.Mx)
	}
	if top := s.TopPaths(1); len(top) != 1 || top[0] != "/a" {
		t.Fatalf("top=%v", top)
	}
}

// The result must not depend on how many goroutines did the work.
func TestAggregateIsDeterministicAcrossWorkers(t *testing.T) {
	var lines []string
	for i := 0; i < 5000; i++ {
		lines = append(lines, fmt.Sprintf("2026-03-01T10:00:00Z GET /p%d %d %dms", i%7, 200+(i%4)*100, i%250))
	}
	base := Aggregate(lines, 1)
	for _, w := range []int{2, 4, 16} {
		got := Aggregate(lines, w)
		if got.Total != base.Total || got.P95 != base.P95 || got.ErrorRate != base.ErrorRate {
			t.Fatalf("workers=%d gave a different result", w)
		}
	}
}

func TestEmptyInput(t *testing.T) {
	s := Aggregate(nil, 4)
	if s.Total != 0 || s.ErrorRate != 0 {
		t.Fatalf("unexpected %+v", s)
	}
}

func BenchmarkAggregate(b *testing.B) {
	var lines []string
	for i := 0; i < 100000; i++ {
		lines = append(lines, fmt.Sprintf("2026-03-01T10:00:00Z GET /p%d 200 %dms", i%50, i%900))
	}
	b.ResetTimer()
	for i := 0; i < b.N; i++ {
		Aggregate(lines, 8)
	}
}
