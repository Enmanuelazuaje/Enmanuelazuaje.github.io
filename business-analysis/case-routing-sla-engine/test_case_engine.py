"""Acceptance tests, written from the user stories in the delivery kit (US-xx)."""
import json
from datetime import datetime

import pytest

from case_engine import CONFIG_PATH, CaseEngine, RuleError, kpi_report

MON = datetime(2026, 12, 14, 9, 0)  # Monday 14 Dec 2026


@pytest.fixture
def engine():
    return CaseEngine.from_file()


def new(engine, at=MON, **kw):
    payload = {"title": "Slow connection", "account": "Umbrella", "channel": "Phone",
               "category": "Technical", "priority": "Normal", **kw}
    return engine.create_case(payload, at)


# ---- business calendar --------------------------------------------------
def test_minutes_inside_one_day(engine):
    assert engine.calendar.add_minutes(MON, 120) == datetime(2026, 12, 14, 11, 0)


def test_friday_evening_rolls_to_monday(engine):
    fri = datetime(2026, 12, 11, 17, 0)
    assert engine.calendar.add_minutes(fri, 120) == datetime(2026, 12, 14, 9, 0)


def test_holiday_is_skipped(engine):
    mon_evening = datetime(2026, 12, 7, 17, 0)        # 8 Dec is a holiday
    assert engine.calendar.add_minutes(mon_evening, 120) == datetime(2026, 12, 9, 9, 0)


def test_minutes_between_ignores_nights(engine):
    assert engine.calendar.minutes_between(datetime(2026, 12, 14, 17, 0),
                                           datetime(2026, 12, 15, 9, 0)) == 120


# ---- US-03 routing ------------------------------------------------------
def test_premier_wins_over_billing(engine):
    c = new(engine, customer_tier="Premier", category="Billing")
    assert (c.queue, c.routed_by) == ("VIP Support", "Premier customers")


def test_complaint_keyword_routes_to_complaints(engine):
    c = new(engine, title="Queja por cobro doble", category="Billing")
    assert c.queue == "Complaints"


def test_high_technical_goes_to_tier2_and_normal_does_not(engine):
    assert new(engine, priority="High").queue == "Technical Tier 2"
    assert new(engine, priority="Normal").queue == "General Tier 1"


def test_rule_with_unknown_queue_is_rejected():
    bad = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    bad["routing_rules"][0]["queue"] = "Ghost queue"
    with pytest.raises(RuleError, match="unknown queue"):
        CaseEngine(bad)


# ---- US-02 record creation rules ----------------------------------------
def test_email_defaults_and_urgent_escalation(engine):
    c = engine.create_case({"title": "URGENT: outage at plant", "account": "Umbrella", "channel": "Email"}, MON)
    assert (c.category, c.priority) == ("General Inquiry", "High")


def test_required_fields(engine):
    with pytest.raises(RuleError, match="'account' is required"):
        engine.create_case({"title": "x", "channel": "Web"}, MON)


# ---- US-06 entitlements -------------------------------------------------
def test_entitlement_decrements_and_then_blocks(engine):
    for _ in range(2):
        c = new(engine, account="Globex")
        engine.set_status(c, "Problem Solved", MON)
    with pytest.raises(RuleError, match="no remaining cases"):
        new(engine, account="Globex")


def test_unrestricted_entitlement_allows_creation(engine):
    assert new(engine, account="Initech").entitlement == "Initech Flex"


def test_premier_entitlement_uses_premier_sla(engine):
    c = new(engine, account="ACME Corp", priority="High")
    assert c.sla["first_response"]["fail_at"] == datetime(2026, 12, 14, 9, 30)


# ---- US-04 lifecycle ----------------------------------------------------
def test_invalid_transition_is_blocked(engine):
    c = new(engine)
    engine.set_status(c, "Problem Solved", MON)
    with pytest.raises(RuleError, match="cannot move"):
        engine.set_status(c, "In Progress", MON)


# ---- US-05 SLA ----------------------------------------------------------
def test_waiting_for_details_pauses_and_extends_sla(engine):
    c = new(engine)                                    # Normal: resolve 2400 min = 4 days
    before = c.sla["resolve"]["fail_at"]
    engine.set_status(c, "Waiting for Details", datetime(2026, 12, 14, 10, 0))
    assert engine.kpi_status(c, "resolve", datetime(2026, 12, 30, 10, 0)) == "Paused"
    engine.set_status(c, "In Progress", datetime(2026, 12, 15, 10, 0))   # 600 business minutes
    assert c.sla["resolve"]["fail_at"] == engine.calendar.add_minutes(before, 600)


def test_kpi_states(engine):
    c = new(engine, priority="High")                   # first response 120 min, warn at 90
    assert engine.kpi_status(c, "first_response", datetime(2026, 12, 14, 9, 30)) == "In Progress"
    assert engine.kpi_status(c, "first_response", datetime(2026, 12, 14, 10, 45)) == "Nearing Noncompliance"
    assert engine.kpi_status(c, "first_response", datetime(2026, 12, 14, 11, 30)) == "Noncompliant"
    engine.respond(c, datetime(2026, 12, 14, 10, 0))
    assert engine.kpi_status(c, "first_response", datetime(2026, 12, 20)) == "Succeeded"


def test_report_compliance(engine):
    ok, late = new(engine), new(engine)
    engine.respond(ok, datetime(2026, 12, 14, 9, 10))
    engine.respond(late, datetime(2026, 12, 15, 9, 0))
    row = kpi_report(engine, [ok, late], datetime(2026, 12, 15, 12, 0))[0]
    assert row["queue"] == "General Tier 1"
    assert row["first_response_sla_pct"] == 50.0
