"""
Threat detector for authentication and firewall logs.

Reads JSON-lines security events and raises alerts mapped to MITRE ATT&CK:

  T1110      Brute Force                     many failed logins from one IP
  T1110.003  Password Spraying               one IP failing against many users
  T1078      Valid Accounts (compromise)     a success right after a brute-force burst
  T1078      Valid Accounts (impossible travel)  same user, two places too far apart in time
  T1046      Network Service Discovery       one IP probing many ports quickly

Standard library only.
"""

from __future__ import annotations

import argparse
import ipaddress
import json
import math
import sys
from collections import defaultdict, deque
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Iterable

SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}


@dataclass(frozen=True)
class Event:
    ts: datetime
    kind: str  # "auth" or "conn"
    src_ip: str
    user: str | None = None
    result: str | None = None  # "success" / "fail"
    dst_port: int | None = None
    country: str | None = None
    lat: float | None = None
    lon: float | None = None


@dataclass
class Alert:
    rule: str
    mitre: str
    severity: str
    src_ip: str
    first_seen: str
    last_seen: str
    detail: str
    evidence: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Thresholds:
    brute_force_failures: int = 5
    brute_force_window: timedelta = timedelta(minutes=5)
    spray_users: int = 4
    spray_window: timedelta = timedelta(minutes=10)
    compromise_window: timedelta = timedelta(minutes=15)
    scan_ports: int = 15
    scan_window: timedelta = timedelta(seconds=60)
    max_travel_kmh: float = 900.0  # roughly a commercial flight


def parse_event(line: str) -> Event | None:
    """Parses one JSON line. Returns None for blank or malformed lines instead of crashing."""
    line = line.strip()
    if not line:
        return None
    try:
        raw = json.loads(line)
        return Event(
            ts=datetime.fromisoformat(raw["ts"].replace("Z", "+00:00")),
            kind=raw["event"],
            src_ip=raw["src_ip"],
            user=raw.get("user"),
            result=raw.get("result"),
            dst_port=int(raw["dst_port"]) if raw.get("dst_port") is not None else None,
            country=raw.get("country"),
            lat=raw.get("lat"),
            lon=raw.get("lon"),
        )
    except (ValueError, KeyError, TypeError):
        return None


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _iso(ts: datetime) -> str:
    return ts.isoformat().replace("+00:00", "Z")


def detect_brute_force(events: list[Event], t: Thresholds) -> list[Alert]:
    """Sliding window per IP; one alert per burst, not per failed attempt."""
    alerts: list[Alert] = []
    windows: dict[str, deque[Event]] = defaultdict(deque)
    alerted_until: dict[str, datetime] = {}
    for e in events:
        if e.kind != "auth" or e.result != "fail":
            continue
        w = windows[e.src_ip]
        w.append(e)
        while w and e.ts - w[0].ts > t.brute_force_window:
            w.popleft()
        if len(w) >= t.brute_force_failures and e.ts > alerted_until.get(e.src_ip, datetime.min.replace(tzinfo=e.ts.tzinfo)):
            users = sorted({x.user for x in w if x.user})
            alerts.append(Alert(
                rule="ssh_brute_force", mitre="T1110", severity="high", src_ip=e.src_ip,
                first_seen=_iso(w[0].ts), last_seen=_iso(e.ts),
                detail=f"{len(w)} failed logins in {t.brute_force_window} against {', '.join(users)}",
                evidence={"failures": len(w), "users": users},
            ))
            alerted_until[e.src_ip] = e.ts + t.brute_force_window
    return alerts


def detect_password_spray(events: list[Event], t: Thresholds) -> list[Alert]:
    alerts: list[Alert] = []
    windows: dict[str, deque[Event]] = defaultdict(deque)
    alerted: set[str] = set()
    for e in events:
        if e.kind != "auth" or e.result != "fail" or not e.user:
            continue
        w = windows[e.src_ip]
        w.append(e)
        while w and e.ts - w[0].ts > t.spray_window:
            w.popleft()
        users = {x.user for x in w}
        if len(users) >= t.spray_users and e.src_ip not in alerted:
            alerts.append(Alert(
                rule="password_spraying", mitre="T1110.003", severity="high", src_ip=e.src_ip,
                first_seen=_iso(w[0].ts), last_seen=_iso(e.ts),
                detail=f"failed logins against {len(users)} different accounts",
                evidence={"users": sorted(users)},
            ))
            alerted.add(e.src_ip)
    return alerts


def detect_compromise(events: list[Event], brute: list[Alert], t: Thresholds) -> list[Alert]:
    """A successful login from an IP shortly after it was flagged for brute force."""
    flagged = {a.src_ip: datetime.fromisoformat(a.last_seen.replace("Z", "+00:00")) for a in brute}
    alerts: list[Alert] = []
    for e in events:
        if e.kind == "auth" and e.result == "success" and e.src_ip in flagged:
            gap = e.ts - flagged[e.src_ip]
            if timedelta(0) <= gap <= t.compromise_window:
                alerts.append(Alert(
                    rule="login_after_brute_force", mitre="T1078", severity="critical", src_ip=e.src_ip,
                    first_seen=_iso(flagged[e.src_ip]), last_seen=_iso(e.ts),
                    detail=f"account '{e.user}' logged in {int(gap.total_seconds())}s after a brute-force burst",
                    evidence={"user": e.user},
                ))
                del flagged[e.src_ip]
    return alerts


def _is_private(ip: str) -> bool:
    try:
        return ipaddress.ip_address(ip).is_private
    except ValueError:
        return False


def detect_impossible_travel(events: list[Event], t: Thresholds) -> list[Alert]:
    alerts: list[Alert] = []
    last: dict[str, Event] = {}
    for e in events:
        if e.kind != "auth" or e.result != "success" or not e.user or e.lat is None or e.lon is None:
            continue
        if _is_private(e.src_ip):  # internal addresses carry no real geolocation
            continue
        prev = last.get(e.user)
        if prev is not None and prev.lat is not None and prev.lon is not None:
            km = haversine_km(prev.lat, prev.lon, e.lat, e.lon)
            hours = max((e.ts - prev.ts).total_seconds() / 3600, 1e-6)
            speed = km / hours
            if km > 500 and speed > t.max_travel_kmh:
                alerts.append(Alert(
                    rule="impossible_travel", mitre="T1078", severity="high", src_ip=e.src_ip,
                    first_seen=_iso(prev.ts), last_seen=_iso(e.ts),
                    detail=(f"user '{e.user}' logged in from {prev.country} then {e.country}: "
                            f"{km:,.0f} km in {hours * 60:.0f} min ({speed:,.0f} km/h)"),
                    evidence={"user": e.user, "km": round(km), "kmh": round(speed)},
                ))
        last[e.user] = e
    return alerts


def detect_port_scan(events: list[Event], t: Thresholds) -> list[Alert]:
    alerts: list[Alert] = []
    windows: dict[str, deque[Event]] = defaultdict(deque)
    alerted: set[str] = set()
    for e in events:
        if e.kind != "conn" or e.dst_port is None:
            continue
        w = windows[e.src_ip]
        w.append(e)
        while w and e.ts - w[0].ts > t.scan_window:
            w.popleft()
        ports = {x.dst_port for x in w}
        if len(ports) >= t.scan_ports and e.src_ip not in alerted:
            alerts.append(Alert(
                rule="port_scan", mitre="T1046", severity="medium", src_ip=e.src_ip,
                first_seen=_iso(w[0].ts), last_seen=_iso(e.ts),
                detail=f"{len(ports)} distinct ports probed within {t.scan_window.total_seconds():.0f}s",
                evidence={"ports": sorted(p for p in ports if p is not None)},
            ))
            alerted.add(e.src_ip)
    return alerts


def analyze(lines: Iterable[str], t: Thresholds = Thresholds()) -> tuple[list[Alert], int, int]:
    """Returns (alerts sorted by severity then time, events parsed, lines skipped)."""
    events: list[Event] = []
    skipped = 0
    for line in lines:
        if not line.strip():
            continue
        e = parse_event(line)
        if e is None:
            skipped += 1
        else:
            events.append(e)
    events.sort(key=lambda e: e.ts)

    brute = detect_brute_force(events, t)
    alerts = (brute + detect_password_spray(events, t) + detect_compromise(events, brute, t)
              + detect_impossible_travel(events, t) + detect_port_scan(events, t))
    alerts.sort(key=lambda a: (SEVERITY_ORDER[a.severity], a.first_seen))
    return alerts, len(events), skipped


def to_markdown(alerts: list[Alert], parsed: int, skipped: int) -> str:
    out = ["# Threat detection report", "",
           f"Events analyzed: **{parsed}** · malformed lines skipped: **{skipped}** · alerts: **{len(alerts)}**", "",
           "| Severity | Rule | MITRE | Source IP | Detail |", "|---|---|---|---|---|"]
    for a in alerts:
        out.append(f"| {a.severity.upper()} | {a.rule} | {a.mitre} | `{a.src_ip}` | {a.detail} |")
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Detect threats in JSON-lines security logs.")
    p.add_argument("logfile", nargs="?", default="data/security_events.jsonl")
    p.add_argument("--json", action="store_true", help="print alerts as JSON")
    p.add_argument("--fail-on", choices=list(SEVERITY_ORDER), help="exit 2 if any alert is at least this severe")
    args = p.parse_args(argv)

    alerts, parsed, skipped = analyze(Path(args.logfile).read_text(encoding="utf-8").splitlines())
    if args.json:
        print(json.dumps([asdict(a) for a in alerts], indent=2))
    else:
        print(to_markdown(alerts, parsed, skipped))

    if args.fail_on and any(SEVERITY_ORDER[a.severity] <= SEVERITY_ORDER[args.fail_on] for a in alerts):
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
