# AI-Assisted BA Workflow

I use AI tools (GitHub Copilot, Claude, Microsoft Copilot) every day to go faster. I stay
accountable for the content: AI drafts, I verify against the source and the stakeholder.

| Task | Tool | How | My check |
|---|---|---|---|
| Workshop notes → requirements | Claude / M365 Copilot | Transcript in, BR list + open questions out | Every requirement traced to a quote. Ambiguities go back to the stakeholder |
| User stories + Gherkin | Claude | Prompt below | INVEST check, edge cases added from real cases |
| Acceptance tests as code | GitHub Copilot | Write the test name from the AC, Copilot drafts the body | Run it. A test must fail before the config/code exists |
| Process diagrams | Claude → Mermaid | Narrative to flowchart | Walk it with the process owner |
| Status reports | M365 Copilot | Sprint board → exec summary | Numbers checked against the board |
| Research (D365 features) | Copilot / docs search | "Does unified routing support X?" | Always confirmed on Microsoft Learn before it goes in a spec |

## Prompt library

**Requirements extraction**
```
You are a senior business analyst on a Dynamics 365 Customer Service implementation.
From the workshop transcript below, list:
1) business requirements (ID, statement, source quote, MoSCoW guess),
2) decisions made (who decided),
3) open questions, each with the stakeholder who should answer.
Do not invent requirements that are not supported by a quote.
<transcript>...</transcript>
```

**User story + acceptance criteria**
```
Write a user story for: "<requirement>".
Format: As a / I want / so that. Then 3–6 acceptance criteria in Given/When/Then,
including at least one negative case and one edge case about business hours or paused SLAs.
Use D365 terms precisely (queue, routing rule set, SLA KPI, entitlement, status reason).
```

**Spec review**
```
Review this functional specification section as a skeptical CRM architect.
Find: contradictions with the data model, out-of-the-box features we are needlessly customizing,
missing error paths, and untestable statements. Answer as a table: issue | why | suggested fix.
```

## Guardrails
- No client personal data goes into public AI tools. Use anonymized samples or the client's approved tenant (M365 Copilot).
- AI output is a draft. Nothing reaches a client without my review.
- Feature claims are verified on Microsoft Learn, because product capabilities change every release wave.
