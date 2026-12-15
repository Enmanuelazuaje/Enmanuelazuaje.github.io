# Data Model: Dataverse tables for case management

Standard tables are used as is. Custom columns are prefixed `andes_`.

```mermaid
erDiagram
  ACCOUNT ||--o{ CONTACT : "has"
  ACCOUNT ||--o{ ENTITLEMENT : "contracts"
  ENTITLEMENT }o--|| SLA : "applies"
  ACCOUNT ||--o{ INCIDENT : "customer"
  CONTACT ||--o{ INCIDENT : "primary contact"
  INCIDENT }o--o| ENTITLEMENT : "consumes"
  INCIDENT ||--o{ SLAKPIINSTANCE : "first response / resolve by"
  INCIDENT ||--o{ ACTIVITYPOINTER : "email, phone call, task"
  INCIDENT ||--o{ QUEUEITEM : "is in"
  QUEUE ||--o{ QUEUEITEM : "holds"
  INCIDENT ||--o| INCIDENTRESOLUTION : "closed by"
  INCIDENT }o--o{ KNOWLEDGEARTICLE : "knowledgearticleincident"
  INCIDENT }o--o| INCIDENT : "parent case"
```

| Table (logical name) | Key columns used | Custom columns |
|---|---|---|
| Case (`incident`) | ticketnumber, title, customerid, primarycontactid, prioritycode, caseorigincode, statecode, statuscode, entitlementid, slaid, firstresponsebykpiid, resolvebykpiid, isescalated, parentcaseid | `andes_category` (choice), `andes_product` (lookup), `andes_rootcause` (choice), `andes_copilotdraftused` (yes/no) |
| Account | name, `andes_customertier` (Premier/Standard) | `andes_customertier` |
| Entitlement | name, allocationtypecode, remainingterms, restrictcasecreation, slaid | — |
| SLA KPI Instance (`slakpiinstance`) | status (In Progress / Nearing Noncompliance / Succeeded / Noncompliant / Paused / Canceled), warningtime, failuretime, succeededon | — |
| Queue / Queue Item | name, queueviewtype (public/private), workerid | — |
| Knowledge Article | title, statecode, isinternal, `andes_reviewdate` | `andes_reviewdate` |

## Choice values

| Column | Values |
|---|---|
| prioritycode | 1 Critical · 2 High · 3 Normal · 4 Low (Critical added. The OOB High/Normal/Low values are kept) |
| caseorigincode | Phone · Email · Web · Chat (OOB) |
| andes_category | General Inquiry · Billing · Technical · Complaint |
| andes_rootcause | Network · Provisioning · Billing error · Customer equipment · User guidance |

## Data migration (open cases only)

| Source | Target | Rule |
|---|---|---|
| Excel tracker row | Case | Only status ≠ Closed. Created On is preserved (`overriddencreatedon`) |
| Mailbox thread | Email activity | Last 90 days, linked by tracker ID |
| Contract sheet | Entitlement | Remaining terms = contract volume − cases closed YTD |

Quality gates: 0 cases without customer. Duplicate contacts are merged before load.
Reconciliation counts are signed off by the Head of Service.
