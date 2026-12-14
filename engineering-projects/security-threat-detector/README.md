# Security Threat Detector (Python · MITRE ATT&CK)

Reads authentication and firewall logs (JSON lines) and raises alerts mapped to MITRE ATT&CK techniques,
the way a SIEM detection rule would. Standard library only.

| Rule | MITRE | Logic |
|---|---|---|
| `ssh_brute_force` | T1110 Brute Force | ≥ 5 failed logins from one IP in 5 min (one alert per burst, not per attempt) |
| `password_spraying` | T1110.003 Password Spraying | one IP failing against ≥ 4 different accounts in 10 min |
| `login_after_brute_force` | T1078 Valid Accounts | a **successful** login from an IP within 15 min of its brute-force burst → **critical** |
| `impossible_travel` | T1078 Valid Accounts | same user, two public-IP logins whose distance/time needs > 900 km/h (haversine); private IPs ignored |
| `port_scan` | T1046 Network Service Discovery | ≥ 15 distinct ports probed by one IP within 60 s |

## Run

```bash
python detector.py data/security_events.jsonl           # Markdown report
python detector.py data/security_events.jsonl --json    # for a SOAR / ticketing integration
python detector.py data/security_events.jsonl --fail-on critical   # exit 2 → use as a CI or cron gate
```

Output on the sample log (865 events of normal office traffic with five attacks hidden in it, plus a corrupted line):

| Severity | Rule | MITRE | Source IP |
|---|---|---|---|
| CRITICAL | login_after_brute_force | T1078 | 198.51.100.23 |
| HIGH | ssh_brute_force | T1110 | 203.0.113.77 |
| HIGH | ssh_brute_force | T1110 | 198.51.100.23 |
| HIGH | ssh_brute_force / password_spraying | T1110 / T1110.003 | 192.0.2.140 |
| HIGH | impossible_travel | T1078 | 81.2.69.160 |
| MEDIUM | port_scan | T1046 | 45.33.32.156 |

Malformed lines are counted and skipped, never fatal. All IPs are from documentation ranges (RFC 5737) or public examples.

## Tests

```bash
pytest -v      # 11 tests: each rule, its false-positive case, malformed input, CLI exit codes
```
