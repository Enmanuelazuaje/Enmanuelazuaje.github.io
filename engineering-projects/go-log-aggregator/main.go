package main

import (
	"bufio"
	"flag"
	"fmt"
	"os"
	"runtime"
)

func main() {
	path := flag.String("file", "data/access.log", "access log to analyze")
	workers := flag.Int("workers", runtime.NumCPU(), "number of parsing goroutines")
	flag.Parse()

	f, err := os.Open(*path)
	if err != nil {
		fmt.Fprintln(os.Stderr, "error:", err)
		os.Exit(1)
	}
	defer f.Close()

	var lines []string
	sc := bufio.NewScanner(f)
	for sc.Scan() {
		lines = append(lines, sc.Text())
	}
	if err := sc.Err(); err != nil {
		fmt.Fprintln(os.Stderr, "error:", err)
		os.Exit(1)
	}

	fmt.Printf("Access log report — %s (%d workers)\n", *path, *workers)
	fmt.Print(Aggregate(lines, *workers))
}
