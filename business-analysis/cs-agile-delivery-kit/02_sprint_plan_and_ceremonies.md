# Sprint Plan & Ceremonies

Scrum, 2-week sprints, team: PO (client), BA, CRM architect, 2 functional consultants,
1 Power Platform developer, QA. Velocity assumed ≈ 15 points.

| Sprint | Goal | Stories | Points |
|---|---|---|---|
| 0 | Environments, solution layering, data cleansing | — | — |
| 1 | "Every email becomes a case" | US-01, US-02 | 8 |
| 2 | "Cases land in the right queue with the right lifecycle" | US-03, US-04, US-05 (part 1: SLA KPIs + calendar) | 16 |
| 3 | "We keep our promises" | US-05 (pause, warning/failure actions), US-06, US-07 | 15 |
| 4 | "Agents resolve faster" | US-08, US-09 | 13 |
| 5 | "Supervisors see everything, compliance is happy" | US-10, US-11 + UAT + cutover | 10 |

## Definition of Ready (BA owns it)
- The story has a business value statement and Given/When/Then acceptance criteria
- It traces to a BR and an FS section
- Data fields and choices are listed. Security impact is checked
- Dependencies are known and the story is sized by the team

## Definition of Done
- Configured in a managed solution and deployed to Test
- Acceptance tests pass (automated where possible, see `case-routing-sla-engine`)
- The operational manual and the release notes are updated
- The PO accepted the story in the sprint review

## BA role in each ceremony

| Ceremony | What I bring |
|---|---|
| Backlog refinement | Stories at DoR, open questions answered, example cases for edge conditions |
| Sprint planning | Clarify scope and acceptance criteria. Split stories that are too big (e.g. US-05 into calendar/KPIs vs pause/actions) |
| Daily | Unblock functional questions the same day |
| Sprint review | Demo in business language against the KPI it moves |
| Retro | Requirement-quality metrics: stories reopened, defects traced to unclear criteria |

## Change request template

| Field | Example |
|---|---|
| Request | Move Billing ahead of Complaints in routing |
| Requested by / date | Billing lead · 2027-02-03 |
| Impact (simulated) | +38 cases/month to Billing, Complaints first-response SLA +6 pts |
| Effort / risk | 1 pt · low (rule order change, managed solution) |
| Decision | Approved / Rejected / Deferred, by Head of Service |
