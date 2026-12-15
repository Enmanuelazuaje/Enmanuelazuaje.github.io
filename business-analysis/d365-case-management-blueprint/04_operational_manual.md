# Operational Manual: Agent & Supervisor Guide (v1.0)

## Agent daily flow
1. Open **Customer Service workspace → My Queues**. Work Premier/VIP and red SLA timers first.
2. **Pick** a case. It moves to *My Work* and you become the owner.
3. **Identify** stage: confirm the customer and the entitlement (remaining terms are shown on the form). Set the category.
4. Send the first response within the SLA. Use *Draft with Copilot*, **read and edit it**, then send. This stops the First Response timer.
5. Need something from the customer? Set status **Waiting for Details**. The SLA pauses. Don't use *On Hold* for this.
6. **Research**: search knowledge from the case and link the article you used.
7. **Resolve**: choose the resolution type and write a resolution that the customer can understand.
8. No article existed? Click **Create knowledge article from case**.

## Supervisor routines

| When | Action | Where |
|---|---|---|
| Hourly | Check *Nearing Noncompliance* cases, reassign or swarm | Dashboard "SLA at risk" |
| Daily 9:00 | Queue backlog > 2× capacity → move members between queues | Queue dashboard |
| Weekly | Review 10 Copilot drafts for quality, 10 resolved cases for KB linkage | Quality view |
| Monthly | SLA compliance and routing accuracy report to Head of Service | Power BI "Service performance" |

## Do / Don't

| Do | Don't |
|---|---|
| Reply on the existing case thread | Create a new case for a follow-up email |
| Use *Waiting for Details* when the customer owes info | Leave the SLA running while you wait |
| Use *Save & Route* if a case is in the wrong queue | Reassign manually to a person in another team |

## Change control
Changes to routing rules, SLA targets or status transitions go through a **change request**
(template in the delivery kit). The BA simulates the impact, the CRM architect checks
feasibility, and the Head of Service approves. Deployment goes through a managed solution
(Dev → Test → Prod).
