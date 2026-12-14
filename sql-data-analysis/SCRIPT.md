# Speaker notes

A SQL test is rarely about whether you can write a join. It is about whether
you can be trusted with a number someone will make a decision on. Everything
below is aimed at that.

---

## 10-minute walkthrough

| Min | Where | What to say |
|---|---|---|
| 0–1 | Architecture slide | "Five extracts with no contract. The layers exist so that every transformation has exactly one place it can live." |
| 1–3 | Layer 0 + raw_orders | "`all_varchar` on purpose. If I let the reader sniff types, `1,250.50` becomes NULL before I ever see it — and I lose the ability to prove what the source sent." |
| 3–5 | The macros + `to_amount` table | Strongest technical moment. Show the round-trip table. "The rule is: if both separators appear, the last one is the decimal." |
| 5–6 | De-dup + `QUALIFY` | "30 order_ids arrived twice with a different channel. There's no correct one, so the tie-break is written down — and a test proves it held." |
| 6–7 | Grain table from the catalogue | "Declared grain is the most useful comment in a warehouse." |
| 7–8 | SCD Type 2 | The differentiator. "An order from March is valued at March's price." |
| 8–9 | Cohort + Pareto | "Note the triangle — future months are blank, not zero." |
| 9–10 | Tests | "ERROR fails the build. And if I could keep one test, it's reconciliation." |

**If you only get three minutes:** the grain declaration, the SCD2 join, and
the reconciliation test. Those three say "I have run something in production."

---

## The questions you will get

**"Why not just clean it in one big query?"**
Because then there is no place to stand when a number is questioned. The layers
mean I can point at raw and say what arrived, at staging and say what I decided
it meant, and at the mart and say how it was modelled. One query gives you one
answer and no argument.

**"Why keep the raw layer at all? It's duplicated storage."**
It is, and it's cheap. The raw layer is the audit trail. Cleaning that happens
before landing is cleaning nobody can reproduce — you can never answer "did
they send it wrong, or did we parse it wrong?"

**"Why `QUALIFY` instead of a subquery?"**
Same result, one less level of nesting. `QUALIFY` filters on the window
function directly. Where it isn't supported — most engines outside DuckDB,
Snowflake and BigQuery — it's a CTE with `WHERE rn = 1`.

**"Your de-dup keeps `ORDER BY (channel IS NULL), order_date`. Why that?"**
Because there is no correct row in the source. So the rule is a decision, not
an accident: prefer a row where the channel resolved, then the earliest. What
matters is that it's written down and that a uniqueness test proves it held.

**"Why is `stg_order_items` allowed to keep orphan rows?"**
Because the fact's `INNER JOIN` is what drops them and the test is what reports
them. If I filtered them in staging, the warehouse would look healthier than
the source is, and nobody upstream would ever fix it.

**"Walk me through the SCD Type 2."**
Source is a flat price log — no end dates, no current flag. `LAG` drops
revisions where the price didn't actually change, `LEAD` gives the next
version's start, and `valid_to` is the day before it. Closed non-overlapping
intervals, so the fact can join with `BETWEEN`. Two tests guard it: exactly one
current row per product, and no two versions valid on the same day. An SCD2
without those two tests will quietly double-count.

**"Why not store `margin_pct` on the fact?"**
Because averaging a stored percentage across rows gives the wrong answer. The
fact stores additive measures only; ratios are computed at query time from
summed numerators and denominators.

**"Your cohort chart is a triangle. Bug?"**
The opposite. The spine is densified only up to the last observed month.
Filling future months with 0 would report churn for a period that hasn't
happened yet. A zero and a NULL are different, and cohort charts live or die on
that distinction. I also suppress cohorts under 8 customers — a cohort of one
renders as a confident 100% and someone will quote it.

**"How would you make this faster on a billion rows?"**
Nothing in the query, first: partition or cluster the fact on `order_date`,
because that's what everything filters on, and that one change beats every
rewrite. Then the habits — filter before joining, project only needed columns,
keep predicates sargable (`order_date >= '2024-01-01'`, never
`year(order_date) = 2024`, which kills partition pruning). Only after that do I
look at the plan for the join that fans out.

**"How do you test this in production?"**
Same file. That's why the tests are plain SQL and not a framework — they run
against prod from any client. What I'd add there is what row-level tests can't
see: freshness (did the feed stop?) and volume (did we get 10% of the usual
rows?). Both need run history, which needs a scheduler.

**"What's wrong with this project?"**
Reconciliation compares the fact against staging, so if staging is already
wrong it won't catch it. Catching that needs a control total agreed with the
source system and checked against `raw_*`. Also: full rebuild only, no
incremental load — fine at 4,000 rows, not at 4 billion.

---

## If they ask you to change something live

1. **Add a test** — copy any `UNION ALL SELECT 'name', 'ERROR', count(*), '...'`
   block in `04_tests.sql`. Zero rows is a pass; `build.py` picks it up
   automatically.
2. **Add a dimension attribute** — add the column in `02_marts.sql`, rebuild.
   Everything downstream is a view, so nothing else needs touching.
3. **Change the definition of revenue** — one place: the `rev_base` view. That
   is precisely why it exists.

## Before you present

- [ ] `py build.py` and confirm it ends **BUILD OK** on your machine.
- [ ] Have `sql/01_staging.sql` and `sql/02_marts.sql` open in tabs.
- [ ] Read `to_amount` and `dim_product_version` until you can narrate them
      without looking. Those are the two that get asked about.
- [ ] Know your three headline numbers: net revenue, orders, and that the top
      20% of customers drive ~46% of revenue.
