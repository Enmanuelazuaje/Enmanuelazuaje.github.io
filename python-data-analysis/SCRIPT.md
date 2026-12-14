# Speaker notes

Everything below exists so you can **defend every decision**, not just show
the result. In a technical test the code gets looked at for 2 minutes; the
rest of the time is questions.

---

## 10-minute walkthrough

| Min | Where | What to say |
|---|---|---|
| 0–1 | Title slide | "I took a CSV that reproduces the problems of a real export and carried it all the way to five charts. The charts aren't the interesting part — the pipeline is." |
| 1–3 | *The problem* + `quality_report(raw)` | Point at **`category: 21 unique`** when the business has 5, and **`nulls: 0`** when the file is full of `"N/A"`. "I loaded with `dtype=str` on purpose: if I let pandas guess, it hides the mess from me." |
| 3–5 | 8-step table + the `to_numeric` cell | The strongest part. Show the `original_text → parsed_float` table. |
| 5–6 | The log | "1,265 → 1,134 rows. And I can tell you exactly which step each one left at." |
| 6–9 | The 5 charts | One sentence per library (below). |
| 9–10 | Final table | "Explore with `pandas.plot()`, understand with seaborn, publish with matplotlib or Plotly." |

**One sentence per library:**

- **NumPy** — "It doesn't draw, it computes. The histogram, the percentiles and the lognormal density are numpy; matplotlib only paints."
- **pandas** — "`.plot()` is for exploring while I analyse. One line, no ceremony."
- **matplotlib** — "When the chart has to be exact, I work at this level. Here I put labels at the end of each line instead of a legend."
- **seaborn** — "This boxplot is the visual justification of step 7: you can see why the IQR goes per category."
- **Plotly** — "The one thing the other four don't give: interaction." *(hover live)*

---

## The questions you will get

**Why do you drop duplicates at step 5 and not at the start?**
Because before normalizing the text, `"Santiago"` and `"Santiago "` look like
different rows and the duplicate survives. Step order is part of the design,
not an accident.

**Why not use `pd.to_numeric` directly?**
Because it returns `NaN` silently on `"$ 1.250,50"` and you lose the row
without noticing. The rule I implemented: if both separators appear, the last
one is the decimal; if only one appears, a thousands pattern decides.

**Why did you leave 9% nulls in `rating`?**
Because imputing the mean score falsifies customer satisfaction. An honest
null is worth more than an invented number. The column I did impute
(`cost_unit`) uses the median **within its category**, not a global one.

**Why k=3 in the IQR instead of the classic 1.5?**
Because prices are lognormal, not normal. With 1.5 I'd flag roughly 8% of
legitimate electronics sales as anomalous. The 1.5 rule assumes symmetry.

**And why per category?**
A $22 book and an $800 television don't share a scale. A global IQR would flag
all of electronics as outliers.

**Why do you delete some outliers and clip others?**
They're not the same thing. `quantity = -3` is a **data-entry error**: dropped,
it's junk. A high but genuine price is a **legitimate outlier**: winsorized,
because deleting real large customers biases the analysis downwards.

**How would you test this?**
Every step is a pure `DataFrame → DataFrame` function, so it tests in
isolation with `pytest`: I pass a tiny DataFrame carrying the defect I want and
assert the output. `to_numeric` is the obvious candidate to parametrize.

**What if the file had 50 million rows?**
The logic wouldn't change, the engine would: `pd.read_csv(chunksize=...)` if it
has to stay pandas, or move the pipeline to **DuckDB** or **Polars**, which
work out of core. The 8-step sequence is the same.

**What's missing for production?**
Three things: declarative schema validation (**pandera** or **Great
Expectations**) instead of scattered rules; making the pipeline **idempotent**
and versioning its output; and orchestration with alerts when the log drops
more rows than usual — a jump from 10% to 40% means something changed
upstream.

**Why seaborn if matplotlib already does it?**
Seaborn *is* matplotlib underneath. I reach for it when the chart is
statistical (distributions, correlation, facets): what's 30 lines there is one
call here. For fine control I go back to matplotlib.

**Why does no chart have a dual Y axis?**
Because a dual axis lets whoever makes the chart choose where the lines cross —
you can manufacture any correlation by moving the scale. Two measures on
different scales go in two charts, or indexed to a common base.

**Why those colors?**
They live in `style.py`, shared by all three plotting libraries: one color =
one entity, always. The palette is validated for color blindness
(deuteranopia, protanopia, tritanopia) and for contrast against the surface.
Where it fits, I used a direct label instead of a legend: color should never
be the only channel carrying meaning.

---

## If they ask you to change something live

Practise these three — they're the usual asks:

1. **Add a step to the pipeline** — copy the pattern: a function that takes
   `df` and returns `df`, then add it to the `STEPS` list in `cleaning.py`.
   The log picks it up on its own.
2. **Change a chart's grouping** — swap `groupby("city")` for
   `groupby("channel")` in the pandas cell and re-run.
3. **Explain `to_numeric` line by line** — it's the densest function in the
   project and the one that gets asked about most. Read it until you can
   narrate it without looking.

---

## Before you present

- [ ] Open `presentation.ipynb` and hit **Run All**: confirm it runs clean end
      to end on your machine, before anyone is watching.
- [ ] Keep `cleaning.py` open in another tab, in case they want to see code.
- [ ] Test the Plotly hover (it can be slow to load the first time).
- [ ] Read `to_numeric` and `handle_outliers` in full. Those are the two that
      always come up.
