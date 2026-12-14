"""
The three charts the analysis layer earns.

Self-contained on purpose: this project does not import from the Python
analysis project next door. A repo an interviewer clones should run on its own.

Every series here comes straight out of a SQL view — the window functions, the
cohort pivot and the cumulative shares are all computed in the database.
Matplotlib only draws.

Palette is validated for color vision deficiency (deuteranopia, protanopia,
tritanopia) and for contrast against the light chart surface.

Run:  py viz.py     ->  renders all three into outputs/
"""

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap

# --- Categorical (identity) -------------------------------------------------
SERIES_1 = "#2a78d6"   # blue
SERIES_2 = "#eb6834"   # orange
SERIES_3 = "#1baf7a"   # aqua

# --- Sequential (magnitude): one hue, light to dark. Never a rainbow. -------
SEQUENTIAL_BLUE = [
    "#cde2fb", "#b7d3f6", "#9ec5f4", "#86b6ef", "#6da7ec", "#5598e7",
    "#3987e5", "#2a78d6", "#256abf", "#1c5cab", "#184f95", "#104281",
]
CMAP_BLUE = LinearSegmentedColormap.from_list("seq_blue", SEQUENTIAL_BLUE)

SURFACE = "#fcfcfb"
INK = "#0b0b0b"
INK_2 = "#52514e"
INK_MUTED = "#898781"
GRID = "#e1e0d9"
AXIS = "#c3c2b7"


def apply_style():
    from cycler import cycler
    mpl.rcParams.update({
        "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
        "savefig.facecolor": SURFACE, "figure.dpi": 110, "savefig.dpi": 160,
        "savefig.bbox": "tight",
        "font.family": "sans-serif",
        "font.sans-serif": ["Segoe UI", "DejaVu Sans", "sans-serif"],
        "font.size": 10,
        "axes.labelsize": 10, "axes.labelcolor": INK_2,
        "axes.edgecolor": AXIS, "axes.linewidth": 1.0,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "axes.grid.axis": "y", "axes.axisbelow": True,
        "grid.color": GRID, "grid.linewidth": 0.8,
        "xtick.color": INK_MUTED, "ytick.color": INK_MUTED,
        "xtick.labelcolor": INK_2, "ytick.labelcolor": INK_2,
        "xtick.major.size": 0, "ytick.major.size": 0,
        "lines.linewidth": 2.0, "lines.markersize": 8,
        "legend.frameon": False, "legend.fontsize": 9, "legend.labelcolor": INK_2,
        "axes.prop_cycle": cycler(color=[SERIES_1, SERIES_2, SERIES_3]),
    })


def headline(fig, ax, title, subtitle=None):
    """Left-aligned title + subtitle that do not collide."""
    ax.set_title("")
    ax.text(0, 1.115, title, transform=ax.transAxes, fontsize=13.5,
            fontweight="600", color=INK, va="bottom")
    if subtitle:
        ax.text(0, 1.035, subtitle, transform=ax.transAxes, fontsize=9.5,
                color=INK_2, va="bottom")
    fig.subplots_adjust(top=0.83 if subtitle else 0.88)


# ---------------------------------------------------------------------------
def chart_monthly_revenue(df):
    """Revenue by month with its 3-month rolling mean, straight from SQL.

    Both series already come out of analysis_monthly_revenue — the window
    functions ran in the database. Python only draws.
    """
    fig, ax = plt.subplots(figsize=(10, 4.6))
    ax.plot(df["month"], df["net_revenue"], color=SERIES_1, marker="o",
            markersize=4.5, markerfacecolor=SURFACE, markeredgewidth=1.6)
    ax.plot(df["month"], df["rolling_3m_avg"], color=SERIES_2, linestyle="--")

    for series, color, label, dy in [
        ("net_revenue", SERIES_1, "Monthly revenue", 11),
        ("rolling_3m_avg", SERIES_2, "3-month rolling mean", -11),
    ]:
        ax.annotate(label, (df["month"].iloc[-1], df[series].iloc[-1]),
                    xytext=(10, dy), textcoords="offset points", color=color,
                    fontsize=9.5, fontweight="600", va="center")

    peak = df.loc[df["net_revenue"].idxmax()]
    ax.annotate(f"Peak: ${peak['net_revenue']:,.0f}\n{peak['month']:%b %Y}",
                xy=(peak["month"], peak["net_revenue"]), xytext=(-10, 26),
                textcoords="offset points", ha="right", fontsize=9, color=INK_2,
                arrowprops=dict(arrowstyle="-", color=AXIS))

    headline(fig, ax, "Monthly net revenue",
             "Window functions computed in SQL · analysis_monthly_revenue")
    ax.set_ylabel("Net revenue (USD)")
    ax.yaxis.set_major_formatter(lambda v, _: f"${v/1000:,.0f}k")
    ax.margins(x=0.04)
    return fig


def chart_cohort_heatmap(df, max_offset=9, min_cohort_size=8):
    """The cohort matrix. Sequential ramp because the value is a magnitude.

    A diverging or rainbow scale here would invent a midpoint that does not
    exist — retention has no natural centre, only 'more' and 'less'.

    min_cohort_size exists because a cohort of 1 customer renders as a
    confident 100%, and someone will quote it. Percentages off a tiny
    denominator are noise wearing a suit; they get suppressed, not smoothed.

    Cells past the end of the data are absent from the SQL (see the
    last_observed_month filter in analysis_cohort_retention) and stay blank
    here — a month that has not happened is not 0% retention.
    """
    kept = df[(df["months_since"] <= max_offset)
              & (df["cohort_customers"] >= min_cohort_size)]
    matrix = kept.pivot(index="cohort_month", columns="months_since",
                        values="retention_pct")
    sizes = (kept.groupby("cohort_month")["cohort_customers"].first()
                 .reindex(matrix.index))

    fig, ax = plt.subplots(figsize=(11, 6.5))
    im = ax.imshow(matrix.to_numpy(), cmap=CMAP_BLUE, aspect="auto",
                   vmin=0, vmax=float(np.nanmax(matrix.to_numpy())))

    ax.set_xticks(range(matrix.shape[1]))
    ax.set_xticklabels(matrix.columns)
    ax.set_yticks(range(matrix.shape[0]))
    ax.set_yticklabels([f"{d:%b %Y}   n={int(sizes.iloc[i])}"
                        for i, d in enumerate(matrix.index)], fontsize=9)

    # Value in every cell: the legend of a heatmap is the number itself
    threshold = float(np.nanmax(matrix.to_numpy())) * 0.55
    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            v = matrix.iat[i, j]
            if np.isnan(v):
                continue
            ax.text(j, i, f"{v:.0f}", ha="center", va="center", fontsize=8.5,
                    color=SURFACE if v > threshold else INK_2)

    headline(fig, ax, "Cohort retention by signup month",
             "% of each cohort that ordered N months after signing up · analysis_cohort_retention")
    ax.set_xlabel("Months since signup")
    ax.grid(False)
    ax.set_xticks(np.arange(-0.5, matrix.shape[1], 1), minor=True)
    ax.set_yticks(np.arange(-0.5, matrix.shape[0], 1), minor=True)
    ax.grid(which="minor", color=SURFACE, linewidth=2)   # 2px surface gap
    ax.tick_params(which="minor", length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)
    fig.colorbar(im, ax=ax, shrink=0.7, label="Retention %").outline.set_visible(False)
    return fig


def chart_pareto(df):
    """Cumulative revenue share. The 80/20 question, answered exactly."""
    fig, ax = plt.subplots(figsize=(9.5, 4.8))
    ax.plot(df["pct_of_customers"], df["cumulative_pct_of_revenue"],
            color=SERIES_1, linewidth=2.2)
    ax.fill_between(df["pct_of_customers"], df["cumulative_pct_of_revenue"],
                    color=SERIES_1, alpha=0.10)

    # Reference: perfectly even distribution
    ax.plot([0, 100], [0, 100], color=INK_MUTED, linestyle=":", linewidth=1.2)
    ax.annotate("Even distribution", (90, 90), xytext=(-6, 10),
                textcoords="offset points", fontsize=9, color=INK_MUTED, ha="right")

    at_20 = df.loc[df["pct_of_customers"] <= 20, "cumulative_pct_of_revenue"].max()
    ax.plot([20], [at_20], marker="o", markersize=8, color=SERIES_2,
            markeredgecolor=SURFACE, markeredgewidth=2, zorder=5)
    ax.annotate(f"Top 20% of customers\n= {at_20:.0f}% of revenue",
                (20, at_20), xytext=(16, 4), textcoords="offset points",
                fontsize=9.5, color=SERIES_2, fontweight="600", va="bottom")

    headline(fig, ax, "Revenue concentration",
             "Cumulative share of revenue by customer rank · analysis_revenue_pareto")
    ax.set_xlabel("Share of customers (%)")
    ax.set_ylabel("Cumulative share of revenue (%)")
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 101)
    return fig


# ---------------------------------------------------------------------------
def main():
    """Render all three charts from the warehouse into outputs/."""
    from pathlib import Path

    import duckdb

    mpl.use("Agg")
    apply_style()

    base = Path(__file__).parent
    outputs = base / "outputs"
    outputs.mkdir(exist_ok=True)
    con = duckdb.connect(str(base / "warehouse.duckdb"), read_only=True)

    charts = [
        ("1_monthly_revenue.png", chart_monthly_revenue,
         "SELECT * FROM analysis_monthly_revenue ORDER BY month"),
        ("2_cohort_retention.png", chart_cohort_heatmap,
         "SELECT * FROM analysis_cohort_retention ORDER BY cohort_month, months_since"),
        ("3_revenue_pareto.png", chart_pareto,
         "SELECT * FROM analysis_revenue_pareto ORDER BY revenue_rank"),
    ]
    for name, fn, sql in charts:
        fig = fn(con.execute(sql).df())
        fig.savefig(outputs / name)
        plt.close(fig)
        print(f"  saved -> outputs/{name}")

    con.close()


if __name__ == "__main__":
    main()
