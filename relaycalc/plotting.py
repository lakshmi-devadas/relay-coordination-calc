"""Time-current characteristic (TCC) plot on log-log axes."""

from __future__ import annotations

import numpy as np
import plotly.graph_objects as go

from .coordination import Relay

COLOURS = ["#1c7ed6", "#e8590c", "#2b8a3e", "#ae3ec9", "#c92a2a", "#0c8599"]


def tcc_figure(relays: list[Relay], m_max: float = 20.0) -> go.Figure:
    i_min = min(r.pickup_a for r in relays)
    i_max = max(r.max_fault_a for r in relays) * 1.5
    currents = np.geomspace(i_min * 1.01, i_max, 400)

    fig = go.Figure()
    for n, r in enumerate(relays):
        colour = COLOURS[n % len(COLOURS)]
        t = r.time(currents, m_max)
        t = np.where(np.isfinite(t) & (t < 1000), t, np.nan)
        fig.add_trace(go.Scatter(
            x=currents, y=t, mode="lines", name=f"{r.name} ({r.curve.replace('Inverse', 'Inv.')})",
            line=dict(color=colour, width=2.5),
            hovertemplate="%{x:,.0f} A → %{y:.3f} s<extra>" + r.name + "</extra>",
        ))
        fig.add_vline(x=r.max_fault_a, line=dict(color=colour, dash="dot", width=1),
                      annotation_text=f"{r.name} max", annotation_position="bottom right",
                      annotation_font_size=10, annotation_font_color=colour)

    decades = [m * 10.0 ** e for e in range(-2, 7) for m in (1, 2, 5)]
    x_ticks = [v for v in decades if i_min * 0.5 <= v <= i_max * 2]
    fig.update_xaxes(type="log", title="Current (primary A)", tickvals=x_ticks,
                     ticktext=[f"{v:,.0f}" for v in x_ticks],
                     showgrid=True, gridcolor="rgba(128,128,128,0.25)")
    y_ticks = [v for v in decades if 0.01 <= v <= 100]
    fig.update_yaxes(type="log", title="Operating time (s)", range=[np.log10(0.01), np.log10(100)],
                     tickvals=y_ticks, ticktext=[f"{v:g}" for v in y_ticks],
                     showgrid=True, gridcolor="rgba(128,128,128,0.25)")
    fig.update_layout(height=520, margin=dict(l=10, r=10, t=40, b=10),
                      legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
                      hovermode="x unified")
    return fig
