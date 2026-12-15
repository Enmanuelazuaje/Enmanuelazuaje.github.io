# Customer Service Agile Delivery Kit

How I run the business analysis on a Dynamics 365 Customer Service project in Agile: from the
first workshop to UAT, with every requirement traceable to a test.

| File | Content |
|---|---|
| [`01_workshop_kit.md`](01_workshop_kit.md) | 5-workshop plan, sample agenda, case-management elicitation questions, decision log |
| [`backlog.csv`](backlog.csv) | 11 user stories (US-01..US-11) with Given/When/Then, MoSCoW, points, sprint, **traceability to BR/FS and to automated tests** |
| [`02_sprint_plan_and_ceremonies.md`](02_sprint_plan_and_ceremonies.md) | Release plan by sprint goal, DoR/DoD, the BA's role in each ceremony, change-request template |
| [`03_ai_assisted_ba_workflow.md`](03_ai_assisted_ba_workflow.md) | How I use Copilot/Claude day to day, prompt library and guardrails |

**Traceability chain:** BR-03 (BRD) → FS-4 SLA (functional spec) → US-05 (backlog) →
`test_waiting_for_details_pauses_and_extends_sla` (engine test, runs in CI).
