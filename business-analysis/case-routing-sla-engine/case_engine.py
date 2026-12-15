"""Case management engine modelled on Dynamics 365 Customer Service.

It is a reference model, not a replacement for D365. I use it to check a
functional design before configuring it: routing rules, record-creation rules,
SLA KPIs on business hours with pause/resume, entitlements and the case status
lifecycle. Every behaviour comes from config/case_management.json, the same
way a D365 solution is driven by configuration rather than code.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from pathlib import Path

CONFIG_PATH = Path(__file__).resolve().parent / "config" / "case_management.json"
KPIS = ("first_response", "resolve")


class RuleError(ValueError):
    """A business rule blocked the operation (like a D365 business-rule error)."""


# --------------------------------------------------------------------------- calendar
@dataclass(frozen=True)
class BusinessCalendar:
    start: time
    end: time
    workdays: frozenset[int]
    holidays: frozenset[date]

    @classmethod
    def from_config(cls, cfg: dict) -> "BusinessCalendar":
        return cls(
            time.fromisoformat(cfg["start"]),
            time.fromisoformat(cfg["end"]),
            frozenset(cfg["workdays"]),
            frozenset(date.fromisoformat(d) for d in cfg.get("holidays", [])),
        )

    def is_workday(self, d: date) -> bool:
        return d.weekday() in self.workdays and d not in self.holidays

    def add_minutes(self, start: datetime, minutes: float) -> datetime:
        """Move `minutes` of working time forward from `start`."""
        remaining = timedelta(minutes=minutes)
        cursor = start
        while True:
            d = cursor.date()
            if self.is_workday(d):
                open_, close = datetime.combine(d, self.start), datetime.combine(d, self.end)
                cursor = max(cursor, open_)
                if cursor < close:
                    if remaining <= close - cursor:
                        return cursor + remaining
                    remaining -= close - cursor
            cursor = datetime.combine(d + timedelta(days=1), time.min)

    def minutes_between(self, a: datetime, b: datetime) -> int:
        if b <= a:
            return 0
        total = timedelta()
        d = a.date()
        while d <= b.date():
            if self.is_workday(d):
                lo = max(a, datetime.combine(d, self.start))
                hi = min(b, datetime.combine(d, self.end))
                if hi > lo:
                    total += hi - lo
            d += timedelta(days=1)
        return int(total.total_seconds() // 60)


# --------------------------------------------------------------------------- case
@dataclass
class Case:
    case_id: str
    title: str
    account: str
    customer_tier: str
    category: str
    priority: str
    channel: str
    created_on: datetime
    status: str = "Active"
    status_reason: str = "In Progress"
    queue: str = ""
    routed_by: str = ""
    entitlement: str | None = None
    sla_profile: str = "Standard"
    sla: dict = field(default_factory=dict)  # kpi -> {"warn_at", "fail_at", "met_on"}
    paused_since: datetime | None = None
    first_responded_on: datetime | None = None
    resolved_on: datetime | None = None
    history: list = field(default_factory=list)


def _matches(cond: dict, case: Case) -> bool:
    actual, op, value = getattr(case, cond["field"]), cond["op"], cond["value"]
    if op == "eq":
        return actual == value
    if op == "in":
        return actual in value
    if op == "contains_any":
        text = str(actual).lower()
        return any(v.lower() in text for v in value)
    raise RuleError(f"unknown operator '{op}' in routing rule")


# --------------------------------------------------------------------------- engine
class CaseEngine:
    def __init__(self, config: dict):
        self.calendar = BusinessCalendar.from_config(config["business_hours"])
        self.status_reasons = config["status_reasons"]
        self.transitions = config["status_transitions"]
        self.creation_rules = config["record_creation_rules"]
        self.queues = {q["name"] for q in config["queues"]}
        self.default_queue = config["default_queue"]
        self.rules = sorted(config["routing_rules"], key=lambda r: r["order"])
        self.sla_cfg = config["sla"]
        self.entitlements = {e["account"]: dict(e) for e in config["entitlements"]}
        self._seq = 0
        for rule in self.rules:
            if rule["queue"] not in self.queues:
                raise RuleError(f"rule '{rule['name']}' targets unknown queue '{rule['queue']}'")

    @classmethod
    def from_file(cls, path: Path = CONFIG_PATH) -> "CaseEngine":
        return cls(json.loads(Path(path).read_text(encoding="utf-8")))

    # ---- creation --------------------------------------------------------
    def create_case(self, payload: dict, at: datetime) -> Case:
        for required in ("title", "account", "channel"):
            if not payload.get(required):
                raise RuleError(f"'{required}' is required")
        rule = self.creation_rules.get(payload["channel"])
        if rule is None:
            raise RuleError(f"no record creation rule for channel '{payload['channel']}'")

        data = {**rule["defaults"], **{k: v for k, v in payload.items() if v}}
        title = data["title"].lower()
        if any(k in title for k in rule["escalate_keywords"]) and data["priority"] in ("Low", "Normal"):
            data["priority"] = "High"

        ent = self.entitlements.get(data["account"])
        if ent and ent["remaining"] <= 0 and ent["restrict_case_creation"]:
            raise RuleError(f"entitlement '{ent['name']}' has no remaining cases")

        self._seq += 1
        case = Case(
            case_id=f"CAS-{self._seq:05d}",
            title=data["title"],
            account=data["account"],
            customer_tier=data.get("customer_tier", "Standard"),
            category=data["category"],
            priority=data["priority"],
            channel=data["channel"],
            created_on=at,
            entitlement=ent["name"] if ent else None,
            sla_profile=ent["sla_profile"] if ent else "Standard",
        )
        self._route(case)
        self._apply_sla(case)
        case.history.append((at, "created", f"{case.priority} → {case.queue}"))
        return case

    def _route(self, case: Case) -> None:
        for rule in self.rules:
            if all(_matches(c, case) for c in rule["conditions"]):
                case.queue, case.routed_by = rule["queue"], rule["name"]
                return
        case.queue, case.routed_by = self.default_queue, "default"

    def _apply_sla(self, case: Case) -> None:
        targets = self.sla_cfg["profiles"][case.sla_profile][case.priority]
        pct = self.sla_cfg["warning_pct"] / 100
        for kpi in KPIS:
            minutes = targets[kpi]
            case.sla[kpi] = {
                "warn_at": self.calendar.add_minutes(case.created_on, minutes * pct),
                "fail_at": self.calendar.add_minutes(case.created_on, minutes),
                "met_on": None,
            }

    # ---- lifecycle -------------------------------------------------------
    def respond(self, case: Case, at: datetime) -> None:
        if case.first_responded_on is None:
            case.first_responded_on = at
            case.sla["first_response"]["met_on"] = at
            case.history.append((at, "first response", ""))

    def set_status(self, case: Case, reason: str, at: datetime) -> None:
        if reason not in self.transitions.get(case.status_reason, []):
            raise RuleError(f"cannot move from '{case.status_reason}' to '{reason}'")
        pause = set(self.sla_cfg["pause_reasons"])

        if case.paused_since is not None and reason not in pause:
            self._resume(case, at)
        if reason in pause and case.paused_since is None:
            case.paused_since = at

        case.status_reason, case.status = reason, self.status_reasons[reason]
        case.history.append((at, "status", reason))
        if case.status == "Resolved":
            self._resolve(case, at)

    def _resume(self, case: Case, at: datetime) -> None:
        paused = self.calendar.minutes_between(case.paused_since, at)
        for kpi in case.sla.values():
            if kpi["met_on"] is None:
                kpi["warn_at"] = self.calendar.add_minutes(kpi["warn_at"], paused)
                kpi["fail_at"] = self.calendar.add_minutes(kpi["fail_at"], paused)
        case.paused_since = None
        case.history.append((at, "sla resumed", f"+{paused} business min"))

    def _resolve(self, case: Case, at: datetime) -> None:
        self.respond(case, at)  # a resolution is also a response to the customer
        case.resolved_on = at
        case.sla["resolve"]["met_on"] = at
        ent = self.entitlements.get(case.account)
        if ent:
            ent["remaining"] -= 1

    # ---- SLA status ------------------------------------------------------
    def kpi_status(self, case: Case, kpi: str, now: datetime) -> str:
        k = case.sla[kpi]
        if k["met_on"] is not None:
            return "Succeeded" if k["met_on"] <= k["fail_at"] else "Noncompliant"
        if case.status == "Cancelled":
            return "Canceled"
        if case.paused_since is not None:
            return "Paused"
        if now > k["fail_at"]:
            return "Noncompliant"
        if now >= k["warn_at"]:
            return "Nearing Noncompliance"
        return "In Progress"


# --------------------------------------------------------------------------- reporting
def kpi_report(engine: CaseEngine, cases: list[Case], now: datetime) -> list[dict]:
    rows: dict[str, dict] = {}
    for c in cases:
        r = rows.setdefault(c.queue, {"queue": c.queue, "cases": 0, "resolved": 0,
                                      "fr_ok": 0, "fr_done": 0, "res_ok": 0, "res_done": 0,
                                      "at_risk": 0, "minutes": 0})
        r["cases"] += 1
        for kpi, ok, done in (("first_response", "fr_ok", "fr_done"), ("resolve", "res_ok", "res_done")):
            s = engine.kpi_status(c, kpi, now)
            if s in ("Succeeded", "Noncompliant"):
                r[done] += 1
                r[ok] += s == "Succeeded"
            if s == "Nearing Noncompliance":
                r["at_risk"] += 1
        if c.resolved_on:
            r["resolved"] += 1
            r["minutes"] += engine.calendar.minutes_between(c.created_on, c.resolved_on)

    out = []
    for r in sorted(rows.values(), key=lambda x: -x["cases"]):
        out.append({
            "queue": r["queue"],
            "cases": r["cases"],
            "resolved": r["resolved"],
            "first_response_sla_pct": round(100 * r["fr_ok"] / r["fr_done"], 1) if r["fr_done"] else None,
            "resolve_sla_pct": round(100 * r["res_ok"] / r["res_done"], 1) if r["res_done"] else None,
            "kpis_at_risk": r["at_risk"],
            "avg_business_hours_to_resolve": round(r["minutes"] / r["resolved"] / 60, 1) if r["resolved"] else None,
        })
    return out
