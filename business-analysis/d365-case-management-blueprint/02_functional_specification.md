# Functional Specification: Case Management in Dynamics 365 Customer Service

Traces to the BRD (BR-xx) and to the backlog (US-xx). Each section ends with the D365
configuration it produces, so a developer or functional consultant can build it directly.

---

## FS-1 Case intake: record creation and update rules (BR-01 · US-01, US-02)

| Channel | Rule | Customer match | Defaults | Special logic |
|---|---|---|---|---|
| Email (support@) | Record creation & update rule on the queue mailbox | Sender email → Contact; unknown sender → create Contact | Origin = Email, Priority = Normal, Category = General Inquiry | Subject contains *urgent / outage / caído* → Priority High. A reply on an open case **updates** that case (regarding) and does not create a new one |
| Web form | Power Pages form → Case | Signed-in contact | Origin = Web, Priority = Low | Required: category, description, product |
| Phone | Agent creates the case from Contact (quick create) | Search by phone / ID | Origin = Phone | Business rule: description is mandatory |
| Chat | Omnichannel conversation → Case | Authenticated chat | Origin = Chat | Conversation transcript linked to the case |

**Do not create a case when:** the sender is on the block list (noreply@, marketing domains),
or an open case for the same contact and subject exists from the last 24 h (appended instead).

> **Config:** 2 record creation & update rules (email, chat) · duplicate detection rule on
> Case (contact + normalized title + open) · business rule "Description required for Phone".

---

## FS-2 Case lifecycle (BR-05 · US-04)

| State | Status reason | Allowed next | Notes |
|---|---|---|---|
| Active | In Progress | On Hold, Waiting for Details, Researching, Resolved, Canceled | Default on create |
| Active | On Hold | In Progress, Canceled | **Pauses SLA** |
| Active | Waiting for Details | In Progress, Canceled | **Pauses SLA**. Auto-reminder after 3 business days, auto-cancel after 10 |
| Active | Researching | In Progress, On Hold, Resolved | |
| Resolved | Problem Solved / Information Provided | (reactivate only by supervisor) | Resolution activity required |
| Cancelled | Canceled | — | Reason mandatory |

> **Config:** status reason transitions enabled on Case (`Status Reason Transitions` in
> the table settings) exactly as the table above · SLA pause statuses = On Hold, Waiting for Details
> (Service Configuration settings).

### Business process flow: "Standard Case Resolution"

```mermaid
flowchart LR
  I[Identify\nCustomer ✔\nEntitlement ✔\nCategory ✔] --> R[Research\nKB article searched\nRoot cause] --> S[Resolve\nResolution type\nCustomer confirmed] --> C[Close\nCSAT sent]
```

Required fields per stage block moving forward. Branch: if Category = Complaint, an extra
stage **"Customer Relations review"** is inserted before Resolve.

---

## FS-3 Queues and routing (BR-02 · US-03)

| Queue | Type | Members | Purpose |
|---|---|---|---|
| VIP Support | Private | Premier Desk team | Premier-tier accounts |
| Complaints | Private | Customer Relations | Regulated complaint handling (PQR) |
| Billing | Public | Billing Specialists | Invoices, charges, refunds |
| Technical Tier 2 | Private | Network Engineers | High/Critical technical incidents |
| General Tier 1 | Public | Front line | Everything else (default) |

**Routing rule set "Andes Case Routing v1"**: evaluated in order, first match wins:

| Order | Rule item | Condition | Route to |
|---|---|---|---|
| 10 | Premier customers | Customer.Tier = Premier | VIP Support |
| 20 | Complaints | Title contains complaint / queja / reclamo | Complaints |
| 30 | Billing | Category = Billing | Billing |
| 40 | High technical | Category = Technical AND Priority in (High, Critical) | Technical Tier 2 |
| — | Default | — | General Tier 1 |

*Design decision:* Premier is evaluated **before** Complaints, so a Premier complaint stays
with the account team that knows the customer. Customer Relations is added as a follower.
This was agreed in Workshop 3 (see delivery kit, decision log D-07).

*Unified routing upgrade path:* for chat and later for email, use unified routing with
assignment by **skills (language, product) + capacity**. Rule order above becomes the
"route to queue" rule set, and intelligent skill finder is evaluated in phase 2.

> **Config:** 5 queues + teams · 1 routing rule set, 4 items, activated · "Save & Route"
> enabled for manual re-routing · Power Automate flow "Apply routing on create" for web cases.

---

## FS-4 Service-level agreements (BR-03 · US-05)

Two SLAs, both on the **Colombia Service Calendar** (Mon–Fri 08:00–18:00, national holidays):

| SLA | Applies when | Priority | First response | Resolve by |
|---|---|---|---|---|
| Standard SLA | Default / Standard entitlement | Critical · High · Normal · Low | 1 h · 2 h · 4 h · 8 h | 8 h · 16 h · 40 h · 80 h |
| Premier SLA | Entitlement with Premier profile | Critical · High · Normal · Low | 15 min · 30 min · 1 h · 2 h | 4 h · 8 h · 20 h · 40 h |

- **Warning** at 75% of elapsed time → flag on the timer + email to the queue's team lead.
- **Failure** → case escalated (Escalated = Yes), owner's manager notified, Teams post in the queue channel.
- **Success criteria:** First response = first outbound email / phone call marked "First Response Sent" · Resolve = case resolved.
- Paused time (On Hold, Waiting for Details) does not count.

> **Config:** SLA KPIs "First Response By KPI" and "Resolve By KPI" · 2 SLAs, 8 SLA items each
> with applicable-when on Priority · warning & failure actions in Power Automate · SLA timer
> control on the Case main form.

---

## FS-5 Entitlements (BR-04 · US-06)

| Field | Rule |
|---|---|
| Allocation type | Number of cases |
| Decrease remaining on | Case resolution (not on create) |
| Restrict case creation | Yes for contracted plans. No for "Flex" plans (overage billed) |
| Entitlement → SLA | Premier entitlements carry Premier SLA. Others carry Standard |
| Default entitlement | Auto-applied on case create when the account has exactly one active entitlement |

Agents see the remaining terms on the case. At ≤ 10% remaining, the account manager gets a task.

---

## FS-6 Knowledge management (BR-06 · US-08)

- Article lifecycle: Draft → Needs Review (SME) → Approved → Published → Expired (12-month review).
- **Knowledge search control** on the case form filters by Category and Product. Linking an article to a case is recorded as "article used".
- Agents can create a draft article from a resolved case ("Create KB from case"). Knowledge managers approve it.
- Portal: published articles marked *Public* appear on the self-service portal (deflection).

## FS-7 Copilot in Customer Service (BR-07 · US-09)

| Feature | Use | Guardrail |
|---|---|---|
| Case summary | Shown when a case is transferred or reopened | Read-only, regenerated on demand |
| Draft an email | Agent picks "Draft reply" and Copilot uses the case + knowledge sources | Agent must edit/approve, never auto-sent |
| Ask a question | Copilot answers from approved knowledge articles only | Knowledge sources restricted to *Published* |

Adoption KPI: % of replies started from a Copilot draft. Quality check: weekly sample review by team leads.

## FS-8 Security & compliance (BR-09)

Roles: Customer Service Representative, CS Manager, Knowledge Manager, Complaints Officer.
The Complaints queue and its cases are visible only to the Complaints team (business unit +
team ownership). Auditing is on for Priority, Owner, Status, Customer and ID number. Column
security is on for the national ID column.
