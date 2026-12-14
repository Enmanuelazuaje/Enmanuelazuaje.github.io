"""
Shared visual style for every chart in the project.

One palette for matplotlib, seaborn and plotly, so that all five libraries
produce charts that read as a single system.

The palette is validated for color vision deficiency (deuteranopia,
protanopia, tritanopia) and for contrast against the light surface #fcfcfb.
"""

# --- Categorical palette (identity: one series = one fixed color) ----------
SERIES_1 = "#2a78d6"   # blue   -> primary series
SERIES_2 = "#eb6834"   # orange -> comparison / second series
SERIES_3 = "#1baf7a"   # aqua   -> third series (always direct-labeled)
CATEGORICAL = [SERIES_1, SERIES_2, SERIES_3]

# --- Sequential ramp (continuous magnitude: heatmaps, choropleths) ---------
# A single hue, light to dark. Never a rainbow.
SEQUENTIAL_BLUE = [
    "#cde2fb", "#b7d3f6", "#9ec5f4", "#86b6ef",
    "#6da7ec", "#5598e7", "#3987e5", "#2a78d6",
    "#256abf", "#1c5cab", "#184f95", "#104281",
]

# --- Ink and surfaces (everything that isn't data stays recessive) ---------
SURFACE = "#fcfcfb"    # chart background
INK = "#0b0b0b"        # titles
INK_2 = "#52514e"      # subtitles and axis labels
INK_MUTED = "#898781"  # ticks
GRID = "#e1e0d9"       # gridlines (hairline)
AXIS = "#c3c2b7"       # baseline

TYPEFACE = ["Segoe UI", "DejaVu Sans", "sans-serif"]


def apply_matplotlib_style():
    """Configure matplotlib (and seaborn by inheritance) with the design system.

    Rules applied:
      - No frame: only the left and bottom spines survive.
      - Thin horizontal gridlines, drawn below the data.
      - Thin marks, system typeface, uniform light surface.
    """
    import matplotlib as mpl
    from cycler import cycler

    mpl.rcParams.update({
        "figure.facecolor": SURFACE,
        "axes.facecolor": SURFACE,
        "savefig.facecolor": SURFACE,
        "figure.dpi": 110,
        "savefig.dpi": 160,
        "savefig.bbox": "tight",

        "font.family": "sans-serif",
        "font.sans-serif": TYPEFACE,
        "font.size": 10,

        "axes.titlesize": 13,
        "axes.titleweight": "600",
        "axes.titlecolor": INK,
        "axes.titlelocation": "left",
        "axes.titlepad": 14,
        "axes.labelsize": 10,
        "axes.labelcolor": INK_2,

        "axes.edgecolor": AXIS,
        "axes.linewidth": 1.0,
        "axes.spines.top": False,
        "axes.spines.right": False,

        "axes.grid": True,
        "axes.grid.axis": "y",
        "axes.axisbelow": True,
        "grid.color": GRID,
        "grid.linewidth": 0.8,

        "xtick.color": INK_MUTED,
        "ytick.color": INK_MUTED,
        "xtick.labelcolor": INK_2,
        "ytick.labelcolor": INK_2,
        "xtick.major.size": 0,
        "ytick.major.size": 0,

        "lines.linewidth": 2.0,
        "lines.markersize": 8,

        "legend.frameon": False,
        "legend.fontsize": 9,
        "legend.labelcolor": INK_2,

        "axes.prop_cycle": cycler(color=CATEGORICAL),
    })


def headline(fig, ax, title, subtitle=None):
    """Draw a left-aligned title + subtitle that do not overlap.

    ax.set_title() takes no subtitle, and dropping an ax.text() just below it
    collides (both anchor to the same edge). Here both are placed in axes
    coordinates and the room is reserved with subplots_adjust.
    """
    ax.set_title("")
    ax.text(0, 1.115, title, transform=ax.transAxes, fontsize=13.5,
            fontweight="600", color=INK, va="bottom")
    if subtitle:
        ax.text(0, 1.035, subtitle, transform=ax.transAxes, fontsize=9.5,
                color=INK_2, va="bottom")
    fig.subplots_adjust(top=0.83 if subtitle else 0.88)


def plotly_layout(title, subtitle=None):
    """Return a plotly layout carrying the same design system."""
    return dict(
        title=dict(
            text=f"<b>{title}</b>" + (f"<br><sup>{subtitle}</sup>" if subtitle else ""),
            x=0, xanchor="left", font=dict(size=17, color=INK),
        ),
        paper_bgcolor=SURFACE,
        plot_bgcolor=SURFACE,
        font=dict(family="Segoe UI, sans-serif", size=12, color=INK_2),
        xaxis=dict(showgrid=False, linecolor=AXIS, ticks="", zeroline=False),
        yaxis=dict(gridcolor=GRID, linecolor=AXIS, ticks="", zeroline=False),
        legend=dict(orientation="h", yanchor="bottom", y=1.0, x=0,
                    bgcolor="rgba(0,0,0,0)"),
        margin=dict(l=60, r=30, t=90, b=50),
        hoverlabel=dict(bgcolor=SURFACE, bordercolor=AXIS,
                        font=dict(color=INK, family="Segoe UI, sans-serif")),
    )
