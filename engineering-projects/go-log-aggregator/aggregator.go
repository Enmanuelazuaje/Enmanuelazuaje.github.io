package main

import (
	"errors"
	"fmt"
	"sort"
	"strconv"
	"strings"
	"sync"
	"time"
)

// Entry is one parsed access-log line:
// 2026-03-01T10:00:00Z GET /api/orders 200 123ms
type Entry struct {
	Time     time.Time
	Method   string
	Path     string
	Status   int
	Duration time.Duration
}

// Stats is the aggregated view of a log stream.
type Stats struct {
	Total        int
	Malformed    int
	ByStatus     map[int]int
	ByPath       map[string]int
	ErrorRate    float64 // share of 5xx responses
	P50, P95, Mx time.Duration
}

var errMalformed = errors.New("malformed log line")

// ParseLine turns one log line into an Entry.
func ParseLine(line string) (Entry, error) {
	f := strings.Fields(line)
	if len(f) != 5 {
		return Entry{}, errMalformed
	}
	ts, err := time.Parse(time.RFC3339, f[0])
	if err != nil {
		return Entry{}, errMalformed
	}
	status, err := strconv.Atoi(f[3])
	if err != nil || status < 100 || status > 599 {
		return Entry{}, errMalformed
	}
	d, err := time.ParseDuration(f[4])
	if err != nil || d < 0 {
		return Entry{}, errMalformed
	}
	return Entry{Time: ts, Method: f[1], Path: f[2], Status: status, Duration: d}, nil
}

// partial is what each worker produces for its chunk.
type partial struct {
	byStatus  map[int]int
	byPath    map[string]int
	durations []time.Duration
	malformed int
}

// Aggregate parses lines in parallel with `workers` goroutines and merges the results.
// The fan-out/fan-in shape means no locks are needed while parsing.
func Aggregate(lines []string, workers int) Stats {
	if workers < 1 {
		workers = 1
	}
	jobs := make(chan []string)
	results := make(chan partial)
	var wg sync.WaitGroup

	for w := 0; w < workers; w++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for chunk := range jobs {
				p := partial{byStatus: map[int]int{}, byPath: map[string]int{}}
				for _, l := range chunk {
					if strings.TrimSpace(l) == "" {
						continue
					}
					e, err := ParseLine(l)
					if err != nil {
						p.malformed++
						continue
					}
					p.byStatus[e.Status]++
					p.byPath[e.Path]++
					p.durations = append(p.durations, e.Duration)
				}
				results <- p
			}
		}()
	}

	go func() {
		const chunkSize = 256
		for i := 0; i < len(lines); i += chunkSize {
			end := i + chunkSize
			if end > len(lines) {
				end = len(lines)
			}
			jobs <- lines[i:end]
		}
		close(jobs)
		wg.Wait()
		close(results)
	}()

	s := Stats{ByStatus: map[int]int{}, ByPath: map[string]int{}}
	var all []time.Duration
	for p := range results {
		s.Malformed += p.malformed
		for k, v := range p.byStatus {
			s.ByStatus[k] += v
		}
		for k, v := range p.byPath {
			s.ByPath[k] += v
		}
		all = append(all, p.durations...)
	}

	s.Total = len(all)
	if s.Total == 0 {
		return s
	}
	errors5xx := 0
	for code, n := range s.ByStatus {
		if code >= 500 {
			errors5xx += n
		}
	}
	s.ErrorRate = float64(errors5xx) / float64(s.Total)

	sort.Slice(all, func(i, j int) bool { return all[i] < all[j] })
	s.P50 = nearestRank(all, 0.50)
	s.P95 = nearestRank(all, 0.95)
	s.Mx = all[len(all)-1]
	return s
}

// nearestRank returns the p-th percentile of a sorted slice (nearest-rank method).
func nearestRank(sorted []time.Duration, p float64) time.Duration {
	rank := int(p*float64(len(sorted))+0.999999999) - 1
	if rank < 0 {
		rank = 0
	}
	if rank >= len(sorted) {
		rank = len(sorted) - 1
	}
	return sorted[rank]
}

// TopPaths returns the n busiest endpoints, ties broken alphabetically.
func (s Stats) TopPaths(n int) []string {
	paths := make([]string, 0, len(s.ByPath))
	for p := range s.ByPath {
		paths = append(paths, p)
	}
	sort.Slice(paths, func(i, j int) bool {
		if s.ByPath[paths[i]] != s.ByPath[paths[j]] {
			return s.ByPath[paths[i]] > s.ByPath[paths[j]]
		}
		return paths[i] < paths[j]
	})
	if n < len(paths) {
		paths = paths[:n]
	}
	return paths
}

func (s Stats) String() string {
	var b strings.Builder
	fmt.Fprintf(&b, "Requests     : %d (malformed lines skipped: %d)\n", s.Total, s.Malformed)
	fmt.Fprintf(&b, "5xx rate     : %.2f%%\n", s.ErrorRate*100)
	fmt.Fprintf(&b, "Latency p50  : %v\n", s.P50)
	fmt.Fprintf(&b, "Latency p95  : %v\n", s.P95)
	fmt.Fprintf(&b, "Latency max  : %v\n", s.Mx)
	b.WriteString("Top endpoints:\n")
	for _, p := range s.TopPaths(5) {
		fmt.Fprintf(&b, "  %-22s %d\n", p, s.ByPath[p])
	}
	return b.String()
}
