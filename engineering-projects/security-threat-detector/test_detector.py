import json
from datetime import datetime, timedelta, timezone

import detector as d

T0 = datetime(2026, 5, 1, 9, 0, tzinfo=timezone.utc)


def auth(sec, ip, user, result, country="CO", lat=10.96, lon=-74.78):
    return json.dumps({"ts": (T0 + timedelta(seconds=sec)).isoformat(), "event": "auth", "src_ip": ip,
                       "user": user, "result": result, "country": country, "lat": lat, "lon": lon})


def conn(sec, ip, port):
    return json.dumps({"ts": (T0 + timedelta(seconds=sec)).isoformat(), "event": "conn",
                       "src_ip": ip, "dst_port": port, "action": "deny"})


def rules(alerts):
    return sorted(a.rule for a in alerts)


def test_brute_force_raises_one_alert_per_burst():
    lines = [auth(i * 10, "203.0.113.9", "root", "fail") for i in range(12)]
    alerts, parsed, skipped = d.analyze(lines)
    assert parsed == 12 and skipped == 0
    assert rules(alerts) == ["ssh_brute_force"]
    assert alerts[0].mitre == "T1110"


def test_slow_failures_are_not_brute_force():
    lines = [auth(i * 600, "198.51.100.4", "ana", "fail") for i in range(10)]  # one every 10 min
    assert d.analyze(lines)[0] == []


def test_success_after_brute_force_is_critical():
    lines = [auth(i * 5, "203.0.113.9", "admin", "fail") for i in range(6)]
    lines.append(auth(120, "203.0.113.9", "admin", "success"))
    alerts, _, _ = d.analyze(lines)
    assert "login_after_brute_force" in rules(alerts)
    assert alerts[0].severity == "critical"  # sorted most severe first


def test_password_spraying():
    users = ["ana", "luis", "maria", "jorge"]
    lines = [auth(i * 30, "192.0.2.50", u, "fail") for i, u in enumerate(users)]
    alerts, _, _ = d.analyze(lines)
    assert rules(alerts) == ["password_spraying"]
    assert alerts[0].evidence["users"] == sorted(users)


def test_impossible_travel():
    lines = [
        auth(0, "181.10.0.1", "sofia", "success", "CO", 10.96, -74.78),       # Barranquilla
        auth(1800, "81.2.69.160", "sofia", "success", "ES", 40.41, -3.70),   # Madrid, 30 min later
    ]
    alerts, _, _ = d.analyze(lines)
    assert rules(alerts) == ["impossible_travel"]
    assert alerts[0].evidence["km"] > 7000


def test_realistic_travel_is_fine():
    lines = [
        auth(0, "181.10.0.1", "sofia", "success", "CO", 10.96, -74.78),
        auth(12 * 3600, "81.2.69.160", "sofia", "success", "ES", 40.41, -3.70),  # 12 h later
    ]
    assert d.analyze(lines)[0] == []


def test_port_scan():
    lines = [conn(i, "45.33.32.156", 20 + i) for i in range(20)]
    alerts, _, _ = d.analyze(lines)
    assert rules(alerts) == ["port_scan"]
    assert alerts[0].mitre == "T1046"


def test_malformed_lines_are_skipped_not_fatal():
    alerts, parsed, skipped = d.analyze(["{not json", '{"ts": "nope"}', "", auth(0, "1.1.1.1", "a", "fail")])
    assert parsed == 1 and skipped == 2 and alerts == []


def test_haversine_known_distance():
    assert abs(d.haversine_km(10.96, -74.78, 40.41, -3.70) - 7_700) < 150


def test_cli_fail_on(tmp_path, capsys):
    log = tmp_path / "x.jsonl"
    log.write_text("\n".join(conn(i, "45.33.32.156", 1000 + i) for i in range(20)), encoding="utf-8")
    assert d.main([str(log), "--fail-on", "medium"]) == 2
    assert d.main([str(log), "--fail-on", "high"]) == 0
    assert "port_scan" in capsys.readouterr().out


def test_private_ips_are_excluded_from_travel_checks():
    lines = [
        auth(0, "81.2.69.160", "sofia", "success", "ES", 40.41, -3.70),
        auth(600, "10.0.3.15", "sofia", "success", "CO", 10.96, -74.78),  # office VPN / LAN
    ]
    assert d.analyze(lines)[0] == []
