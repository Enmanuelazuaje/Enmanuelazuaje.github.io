# Requirements Workshop Kit

Five 90-minute workshops over two weeks. Each one has a goal, an output and named decision makers.

| # | Workshop | Attendees | Output |
|---|---|---|---|
| W1 | Vision & pain points | Head of Service, team leads, IT | Problem statement, objectives/KPIs, scope in/out |
| W2 | Case intake & lifecycle walkthrough | Team leads, 3 senior agents | As-is map, status model, BPF stages |
| W3 | Routing & queues | Team leads, workforce planner | Queue list, routing rule order, decision log |
| W4 | SLAs & entitlements | Head of Service, account managers, finance | SLA targets per tier/priority (simulated), entitlement rules |
| W5 | Knowledge, Copilot & reporting | Knowledge manager, agents, compliance | KB lifecycle, Copilot guardrails, dashboard mock-ups |

## W3 agenda (example)
1. **10'** Recap W2 decisions and open questions
2. **20'** Walk 15 real cases from last month: "which team should have taken it?"
3. **30'** Draft the routing rule order on the whiteboard. Debate conflicts (Premier vs Complaint)
4. **20'** Live run of the routing simulation with the proposed rules → queue volumes
5. **10'** Decisions, owners, next steps

## Elicitation question bank: case management
- What makes a contact a *case* and not just a question? Who decides?
- When the customer replies to a closed case, reopen or create a new case? After how many days?
- Which statuses mean "the ball is in the customer's court"? (These pause the SLA.)
- Is the SLA promised in **calendar** or **business** hours? Which holidays? Which time zone?
- Is first response the auto-acknowledgement, or a human reply?
- What happens when a contract's case allowance runs out: block, warn or bill?
- Who may reassign a case across teams? Must the reason be recorded?
- Which data is sensitive (ID numbers, complaints) and who must never see it?
- What would make you trust an AI-drafted reply? What must it never do?

## Decision log (excerpt)

| ID | Decision | Rationale | Decided by | Date |
|---|---|---|---|---|
| D-03 | First response = first human outbound reply, not the auto-acknowledgement | Matches contract wording | Head of Service | W2 |
| D-07 | Premier rule evaluated before Complaints | Account team owns relationship; Customer Relations follows | Team leads | W3 |
| D-09 | Entitlement decremented on resolution, not creation | Cancelled/duplicate cases must not consume volume | Finance + Head of Service | W4 |
| D-11 | Copilot drafts never auto-send | Quality and regulatory risk | Compliance | W5 |
