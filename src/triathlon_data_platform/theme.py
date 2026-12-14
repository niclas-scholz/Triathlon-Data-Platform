"""Single source of truth for Plotly colors, typography and spacing."""

from __future__ import annotations

import plotly.graph_objects as go
import plotly.io as pio

FONT = "Inter, Helvetica Neue, Arial, sans-serif"
TEXT = "#1F2933"
MUTED = "#637381"
GRID = "#E4E7EB"
SURFACE = "#FFFFFF"
PRIMARY = "#2563EB"
POSITIVE = "#2E7D32"
NEGATIVE = "#C0392B"
CATEGORICAL = ["#0072B2", "#E69F00", "#009E73", "#D55E00", "#CC79A7", "#56B4E9"]

RACE_TYPE_COLORS = {"IM": CATEGORICAL[0], "HIM": CATEGORICAL[1]}
SOURCE_COLORS = {"OFFICIAL": CATEGORICAL[0], "COACHCOX": CATEGORICAL[1]}
STATUS_COLORS = {
    "FIN": POSITIVE,
    "DNF": NEGATIVE,
    "DNS": CATEGORICAL[1],
    "DQ": CATEGORICAL[3],
    "UNKNOWN": MUTED,
}
DISCIPLINE_COLORS = {
    "Swim": CATEGORICAL[0],
    "T1": CATEGORICAL[1],
    "Bike": CATEGORICAL[2],
    "T2": CATEGORICAL[3],
    "Run": CATEGORICAL[4],
    "Overall": CATEGORICAL[5],
}


def install_theme() -> None:
    pio.templates["triathlon"] = go.layout.Template(
        layout=go.Layout(
            font=dict(family=FONT, size=13, color=TEXT),
            paper_bgcolor=SURFACE,
            plot_bgcolor=SURFACE,
            colorway=CATEGORICAL,
            title=dict(x=0.04, font=dict(size=18, color=TEXT)),
            xaxis=dict(
                gridcolor=GRID,
                zeroline=False,
                showline=False,
                tickfont=dict(size=12, color=MUTED),
                title=dict(font=dict(size=12, color=MUTED)),
            ),
            yaxis=dict(
                gridcolor=GRID,
                zeroline=False,
                showline=False,
                tickfont=dict(size=12, color=MUTED),
                title=dict(font=dict(size=12, color=MUTED)),
            ),
            legend=dict(
                orientation="h",
                y=1.02,
                x=1,
                yanchor="bottom",
                xanchor="right",
                font=dict(size=12, color=MUTED),
            ),
            margin=dict(l=48, r=24, t=56, b=48),
            hoverlabel=dict(
                bgcolor=SURFACE,
                font=dict(family=FONT, size=12, color=TEXT),
            ),
        )
    )
    pio.templates.default = "plotly_white+triathlon"
