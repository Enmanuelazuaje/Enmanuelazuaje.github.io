# Business Requirements Document: Case Management Modernization

**Client (fictional):** Andes Telecom, B2B and B2C connectivity provider, ~40k cases/month
**Platform:** Microsoft Dynamics 365 Customer Service (Dataverse)
**Author:** Enmanuel Azuaje, Senior Business Analyst · **Version:** 1.2 · **Status:** Approved for build

## 1. Problem statement
Cases arrive through email, phone, web form and chat and land in shared mailboxes and
spreadsheets. There is no single case record, so:

- 18% of emails are answered after 24 hours, and nobody sees it until the customer escalates.
- Premier contracts promise a 30-minute first response, but that promise is not measured anywhere.
- Agents re-ask for details that the customer already sent on another channel.
- Contracted support volume (entitlements) is tracked by hand at month end.

## 2. Objectives and success measures

| # | Objective | KPI | Baseline | Target (6 months) |
|---|---|---|---|---|
| O1 | Respond on time | First-response SLA compliance | not measured | ≥ 90% (Premier ≥ 95%) |
| O2 | Resolve on time | Resolve-by SLA compliance | not measured | ≥ 85% |
| O3 | Route right first time | % cases re-queued manually | ~30% (sampled) | ≤ 10% |
| O4 | Reuse knowledge | Cases resolved with a linked knowledge article | 0% | ≥ 40% |
| O5 | Agent productivity | Average handle time | 22 min | −20% with Copilot assistance |

## 3. Scope
**In:** case intake (4 channels), case lifecycle, queues and routing, SLAs, entitlements,
knowledge base, Copilot case summary and draft email, operational reporting.
**Out (phase 2):** field service work orders, voice-of-customer surveys, ERP billing integration.

## 4. Stakeholders (RACI)

| Activity | Head of Service | Team Leads | Agents | IT / CRM Architect | BA | Compliance |
|---|---|---|---|---|---|---|
| Approve process design | A | C | I | C | R | C |
| Define SLA targets | A | R | I | I | R | C |
| Routing rule design | I | A | C | C | R | I |
| D365 configuration | I | I | I | A/R | C | I |
| UAT | A | R | R | C | R | I |
| Knowledge article governance | A | R | C | I | C | R |

## 5. As-is → To-be process

```mermaid
flowchart LR
  subgraph As-is
    A1[Email / call / web] --> A2[Shared mailbox] --> A3[Lead assigns by hand] --> A4[Agent works in Excel + Outlook]
  end
  subgraph To-be
    B1[Email / phone / web / chat] --> B2[Record creation rule\ncreates Case + links Contact] --> B3[Routing rules\nto queue] --> B4[Agent picks from queue\nSLA timer visible] --> B5[Resolve with KB article\nCopilot summary] --> B6[Entitlement decremented\nCSAT sent]
  end
```

## 6. High-level business requirements

| ID | Requirement | Priority (MoSCoW) |
|---|---|---|
| BR-01 | Every inbound contact creates or updates exactly one case linked to a customer | Must |
| BR-02 | Cases are routed automatically to the correct team without manual triage | Must |
| BR-03 | First-response and resolution times are tracked against contracted SLAs in business hours, excluding time waiting on the customer | Must |
| BR-04 | Case creation respects contracted support entitlements | Must |
| BR-05 | Agents follow a guided, consistent resolution process | Must |
| BR-06 | Agents find and attach knowledge articles from the case | Should |
| BR-07 | AI assistance summarizes long cases and drafts replies; the agent always reviews | Should |
| BR-08 | Supervisors see queue backlog and at-risk SLAs in real time | Must |
| BR-09 | Personal data follows Colombian Law 1581 (habeas data): role-based access, audit on sensitive fields | Must |

## 7. Assumptions, constraints, risks

| Type | Item | Mitigation |
|---|---|---|
| Assumption | Customer master data in Dataverse is ≥ 95% de-duplicated before go-live | Duplicate detection rules + data cleansing sprint |
| Constraint | Out-of-the-box first, low-code second (Power Automate), plugins last | Design authority review on every customization |
| Risk | SLA targets set too aggressively, morale drops | Simulate targets on historical volumes before sign-off (see case-routing-sla-engine) |
| Risk | Agents bypass the process on the phone | BPF required stages + coaching dashboard |
