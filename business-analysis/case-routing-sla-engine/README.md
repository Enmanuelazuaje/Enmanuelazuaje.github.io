# Case Routing & SLA Engine (Dynamics 365 Customer Service model)

A small, tested reference model of **Dynamics 365 Customer Service case management**:
record creation rules, ordered routing rules into queues, SLA KPIs on business hours with
pause/resume, entitlements and the case status lifecycle.

**Why it exists:** in BA work the hard question is never "can D365 do it?". It is "what
happens to our SLA numbers if we change this rule?". This engine answers that *before* anything
is configured. I change `config/case_management.json` during a workshop, run the simulation,
and show stakeholders the impact.

| D365 concept | Where it lives here |
|---|---|
| Record creation & update rules (Email / Phone / Web / Chat) | `record_creation_rules`: channel defaults + keyword escalation |
| Routing rule set (ordered items, first match wins) | `routing_rules` + `default_queue` |
| Queues (public / private, owner team) | `queues` |
| SLA, SLA KPIs, warning & failure, pause statuses | `sla.profiles`, `warning_pct`, `pause_reasons` |
| Customer service schedule + holidays | `business_hours` |
| Entitlements (remaining terms, restrict case creation) | `entitlements` |
| Status / status reason transitions | `status_reasons`, `status_transitions` |

## Run

```powershell
py -m pytest -q        # 17 acceptance tests, mapped to user stories US-02..US-06
py simulate.py         # one simulated month → SLA compliance per queue
```

Sample output (seed 7):

```
339 cases created, 61 blocked by entitlements
queue            | cases | first_response_sla_pct | resolve_sla_pct | avg_business_hours_to_resolve
VIP Support      | 122   | 70.5                   | 75.0            | 18.5
General Tier 1   | 100   | 94.0                   | 81.4            | 18.5
Technical Tier 2 | 44    | 68.2                   | 52.3            | 18.3
```

**How I would read this with the client:** VIP Support misses its 30-minute Premier
first-response target 30% of the time. Premier cases are 36% of volume, but one private
queue owns them. The recommendation is either a capacity change or a Copilot-drafted
first response. Separately, 61 blocked cases show the Globex entitlement is undersized, and
that becomes an account-management conversation, not a CRM problem.

Design docs: [`../d365-case-management-blueprint`](../d365-case-management-blueprint/) · Backlog: [`../cs-agile-delivery-kit`](../cs-agile-delivery-kit/)
