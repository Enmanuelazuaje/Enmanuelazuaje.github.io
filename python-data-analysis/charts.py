"""
One example chart per library, five in total.

  1. NumPy      -> the histogram and density, computed by hand
  2. pandas     -> .plot(), the shortest path from DataFrame to chart
  3. matplotlib -> full control: annotations, direct labels, axes
  4. seaborn    -> statistical charts (distribution) in one line
  5. Plotly     -> interactive, with hover, for HTML/dashboards

All five share style.py, so they read as a single system.

Run:  py charts.py     ->  writes everything to outputs/
"""

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")            # headless backend: only writes files
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

import style
from cleaning import load_raw, clean

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

OUTPUTS = Path(__file__).parent / "outputs"
OUTPUTS.mkdir(exist_ok=True)
style.apply_matplotlib_style()


def _save(fig, name):
    path = OUTPUTS / name
    fig.savefig(path)
    plt.close(fig)
    print(f"  saved -> outputs/{name}")
    return path


# ===========================================================================
# 1. NUMPY  ->  histogram and density computed by hand
# ===========================================================================
def chart_numpy(df):
    """NumPy does not draw: it computes. Here it does ALL the statistics.

    np.histogram, np.percentile and the lognormal density formula come from
    numpy; matplotlib only paints the result. That is the real division of
    labour in an analysis: numpy computes, another library displays.
    """
    x = df["revenue"].astype(float).to_numpy()

    counts, edges = np.histogram(x, bins=40)             # binning with numpy
    centers = (edges[:-1] + edges[1:]) / 2
    width = np.diff(edges)

    # Maximum-likelihood lognormal density, in pure numpy
    logx = np.log(x[x > 0])
    mu, sigma = logx.mean(), logx.std(ddof=1)
    grid = np.linspace(x.min(), np.percentile(x, 99.5), 400)
    density = (np.exp(-((np.log(grid) - mu) ** 2) / (2 * sigma ** 2))
               / (grid * sigma * np.sqrt(2 * np.pi)))
    scaled_density = density * len(x) * width.mean()

    p50, p90 = np.percentile(x, [50, 90])

    fig, ax = plt.subplots(figsize=(9, 5))
    ax.bar(centers, counts, width=width * 0.9, color=style.SERIES_1,
           label="Observed sales")
    ax.plot(grid, scaled_density, color=style.SERIES_2, linewidth=2,
            label="Lognormal fit (numpy)")

    for value, text in [(p50, f"Median\n${p50:,.0f}"), (p90, f"P90\n${p90:,.0f}")]:
        ax.axvline(value, color=style.INK_MUTED, linestyle="--", linewidth=1)
        ax.annotate(text, (value, ax.get_ylim()[1] * 0.92), xytext=(6, 0),
                    textcoords="offset points", fontsize=9, color=style.INK_2)

    style.headline(fig, ax, "Revenue distribution per sale",
                   f"90% of sales fall below ${p90:,.0f}  ·  computed with NumPy")
    ax.set_xlabel("Revenue per sale (USD)")
    ax.set_ylabel("Number of sales")
    ax.legend(loc="upper right")
    return _save(fig, "1_numpy_distribution.png")


# ===========================================================================
# 2. PANDAS  ->  .plot(), from DataFrame to chart in one line
# ===========================================================================
def chart_pandas(df):
    """The pandas advantage: aggregation and chart in the same chain.

    groupby -> sum -> sort_values -> .plot(kind='barh'). Great for fast
    exploration; for the final chart you usually move to matplotlib/seaborn.
    """
    series = (df.groupby("city")["revenue"].sum()
                .astype(float).sort_values())

    fig, ax = plt.subplots(figsize=(9, 5))
    series.plot(kind="barh", ax=ax, color=style.SERIES_1, width=0.62)

    # Direct labels: a number next to the bar beats making people read an axis
    ax.bar_label(ax.containers[0], fmt=lambda v: f"${v/1000:,.0f}k",
                 padding=6, fontsize=9.5, color=style.INK_2)

    leader = series.index[-1]
    share = series.iloc[-1] / series.sum() * 100
    style.headline(fig, ax, "Total revenue by city",
                   f"{leader} accounts for {share:.0f}% of revenue"
                   "  ·  pandas df.plot()")
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.grid(False)                              # direct labels make the grid redundant
    ax.spines["bottom"].set_visible(False)
    ax.set_xticks([])
    ax.set_xlim(0, series.max() * 1.15)
    return _save(fig, "2_pandas_bars.png")


# ===========================================================================
# 3. MATPLOTLIB  ->  full control over every element
# ===========================================================================
def chart_matplotlib(df):
    """When the chart has to be exact, you drop down to matplotlib.

    Monthly series + 3-month rolling mean, with a direct label at the end of
    each line (instead of a floating legend) and an annotation on the peak.
    """
    monthly = df.groupby("month")["revenue"].sum().astype(float).sort_index()
    rolling = monthly.rolling(3, min_periods=1).mean()

    fig, ax = plt.subplots(figsize=(10, 5))
    ax.plot(monthly.index, monthly.to_numpy(), color=style.SERIES_1,
            linewidth=2, marker="o", markersize=4.5,
            markerfacecolor=style.SURFACE, markeredgewidth=1.6)
    ax.plot(rolling.index, rolling.to_numpy(), color=style.SERIES_2,
            linewidth=2, linestyle="--")

    # Direct labels at the end of each series.
    # Both series end at nearly the same value, so they are pushed apart
    # vertically (+/- 10 pt) to keep the text from colliding.
    for s, color, text, dy in [
        (monthly, style.SERIES_1, "Monthly revenue", 10),
        (rolling, style.SERIES_2, "3-month rolling mean", -10),
    ]:
        ax.annotate(text, (s.index[-1], s.iloc[-1]),
                    xytext=(10, dy), textcoords="offset points",
                    color=color, fontsize=9.5, fontweight="600", va="center")

    # Peak annotation
    peak = monthly.idxmax()
    ax.annotate(f"Peak: ${monthly.max():,.0f}\n{peak:%b %Y}",
                xy=(peak, monthly.max()), xytext=(-10, 26),
                textcoords="offset points", fontsize=9, color=style.INK_2,
                ha="right",
                arrowprops=dict(arrowstyle="-", color=style.AXIS, linewidth=1))

    style.headline(fig, ax, "Monthly revenue trend",
                   "The rolling mean filters out month-to-month noise  ·  matplotlib")
    ax.set_ylabel("Revenue (USD)")
    ax.yaxis.set_major_formatter(lambda v, _: f"${v/1000:,.0f}k")
    ax.margins(x=0.04)
    fig.subplots_adjust(right=0.85)   # room on the right for the labels
    return _save(fig, "3_matplotlib_line.png")


# ===========================================================================
# 4. SEABORN  ->  statistical charts in one line
# ===========================================================================
def chart_seaborn(df):
    """Seaborn summarises a distribution without you computing anything.

    A boxplot shows median, quartiles and tails at once. It is the chart that
    justifies step 7 of the cleaning: here you SEE why extreme prices had to
    be handled per category rather than globally.
    """
    order = (df.groupby("category")["unit_price"]
               .median().sort_values(ascending=False).index)

    fig, ax = plt.subplots(figsize=(9.5, 5))
    sns.boxplot(
        data=df, x="unit_price", y="category", order=order, ax=ax,
        color=style.SERIES_1, width=0.55, fliersize=3.5, linewidth=1.2,
        boxprops=dict(alpha=0.85),
        medianprops=dict(color=style.SURFACE, linewidth=2),
        flierprops=dict(markerfacecolor=style.INK_MUTED,
                        markeredgecolor="none", alpha=0.55),
    )
    # The median, as a number, next to each box
    medians = df.groupby("category")["unit_price"].median()
    for i, cat in enumerate(order):
        ax.annotate(f"${medians[cat]:,.0f}", (medians[cat], i),
                    xytext=(0, 20), textcoords="offset points",
                    ha="center", fontsize=9, color=style.INK_2)

    style.headline(fig, ax, "Unit price distribution by category",
                   "Electronics has the long tail: that is why the IQR is "
                   "computed per category, not globally  ·  seaborn")
    ax.set_xlabel("Unit price (USD)")
    ax.set_ylabel("")
    ax.grid(False)
    ax.xaxis.grid(True)
    return _save(fig, "4_seaborn_boxplot.png")


# ===========================================================================
# 5. PLOTLY  ->  interactive (hover, zoom, exportable to HTML)
# ===========================================================================
def chart_plotly(df, show=False):
    """What the other four do not give you: interaction.

    Unified hover (a single box with all 3 channels for the month), zoom, and
    export to a standalone HTML you can open in any browser or embed in a
    dashboard.
    """
    import plotly.graph_objects as go

    pivot = (df.pivot_table(index="month", columns="channel", values="revenue",
                            aggfunc="sum", fill_value=0)
               .astype(float).sort_index())
    channel_order = pivot.sum().sort_values(ascending=False).index
    colors = dict(zip(channel_order, style.CATEGORICAL))

    fig = go.Figure()
    for channel in channel_order:
        fig.add_trace(go.Scatter(
            x=pivot.index, y=pivot[channel], name=channel,
            mode="lines", stackgroup="one",            # stacked area
            line=dict(width=1.5, color=colors[channel]),
            fillcolor=colors[channel],
            hovertemplate="%{fullData.name}: <b>$%{y:,.0f}</b><extra></extra>",
        ))

    # Direct label at the end of each band (not just the legend)
    running = 0
    for channel in channel_order:
        y_end = pivot[channel].iloc[-1]
        fig.add_annotation(x=pivot.index[-1], y=running + y_end / 2,
                           text=f"<b>{channel}</b>", showarrow=False,
                           xanchor="left", xshift=8,
                           font=dict(color=colors[channel], size=12))
        running += y_end

    fig.update_layout(**style.plotly_layout(
        "Monthly revenue by sales channel",
        "Hover over the chart to see the monthly breakdown · Plotly",
    ))
    fig.update_layout(hovermode="x unified", showlegend=True)
    fig.update_yaxes(title="Revenue (USD)", tickprefix="$", separatethousands=True)
    fig.update_xaxes(range=[pivot.index.min(), pivot.index.max() + pd.Timedelta(days=55)])

    path = OUTPUTS / "5_plotly_interactive_area.html"
    fig.write_html(path, include_plotlyjs="cdn")
    print(f"  saved -> outputs/{path.name}  (open it in a browser)")
    if show:
        fig.show()
    return fig


# ===========================================================================
def main():
    raw = load_raw()
    df, _ = clean(raw)
    print(f"Clean data: {len(df):,} rows\n")

    print("Generating charts:")
    chart_numpy(df)
    chart_pandas(df)
    chart_matplotlib(df)
    chart_seaborn(df)
    chart_plotly(df)
    print(f"\nDone. Everything in: {OUTPUTS}")


if __name__ == "__main__":
    main()
