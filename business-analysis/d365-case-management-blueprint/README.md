# Dynamics 365 Customer Service: Case Management Blueprint

The end-to-end analysis and design package for a case management implementation on
**Microsoft Dynamics 365 Customer Service**. The client and the numbers are fictional. The
structure is what I deliver on a real engagement: from the business problem down to
configuration a functional consultant can build.

| # | Document | What it answers |
|---|---|---|
| 1 | [Business Requirements](01_business_requirements.md) | Why, for whom, how success is measured: objectives/KPIs, scope, RACI, as-is → to-be, BR-01..09 |
| 2 | [Functional Specification](02_functional_specification.md) | Intake & record creation rules, case lifecycle + business process flow, queues & routing rule set, SLAs, entitlements, knowledge, Copilot, security |
| 3 | [Data Model](03_data_model.md) | Dataverse ERD (incident, entitlement, SLA KPI instance, queue item, knowledge article), choices, migration rules |
| 4 | [Operational Manual](04_operational_manual.md) | Agent and supervisor procedures, governance and change control |

Related:
- [`case-routing-sla-engine`](../case-routing-sla-engine/): the routing/SLA/entitlement design as tested, runnable rules, used to simulate impact before configuring.
- [`cs-agile-delivery-kit`](../cs-agile-delivery-kit/): workshops, backlog with acceptance criteria, sprint plan, traceability, AI-assisted BA workflow.

**Principles:** configure before you customize · every requirement traceable to a test ·
SLA targets validated with data, not opinion · AI drafts and the human decides.
