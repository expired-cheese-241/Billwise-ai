"""Plotly chart builders harmonized with the BillWise AI Olive & Sage design system.

Only renders charts supported by actual available bill records—never fabricates
historical months.
"""

from typing import List, Optional

import plotly.graph_objects as go

from frontend.design_system.tokens import FONT_STACK, get_theme_tokens
from frontend.state import BillRecord


def _apply_editorial_layout(
    fig: go.Figure,
    title: str,
    yaxis_title: str,
    theme_mode: str = "light",
    height: int = 310,
) -> go.Figure:
    t = get_theme_tokens(theme_mode)
    fig.update_layout(
        title=dict(
            text=title,
            font=dict(family=FONT_STACK, size=14, color=t["text"]),
            x=0.0,
            xanchor="left",
        ),
        font=dict(family=FONT_STACK, size=12, color=t["text_muted"]),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=height,
        margin=dict(l=16, r=16, t=44, b=24),
        hoverlabel=dict(
            bgcolor=t["surface"],
            bordercolor=t["border_strong"],
            font=dict(family=FONT_STACK, size=12, color=t["text"]),
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1.0,
            font=dict(size=11, color=t["text_muted"]),
        ),
        xaxis=dict(
            showgrid=False,
            linecolor=t["border"],
            tickfont=dict(color=t["text_muted"]),
        ),
        yaxis=dict(
            title=dict(text=yaxis_title, font=dict(size=11, color=t["text_muted"])),
            gridcolor=t["border"],
            zerolinecolor=t["border"],
            tickfont=dict(color=t["text_muted"]),
        ),
    )
    return fig


def build_amount_comparison_chart(
    rec: BillRecord, theme_mode: str = "light"
) -> Optional[go.Figure]:
    """Build Current vs Previous bill amount bar/trend chart."""
    res = rec.result
    if res.curr_amount is None:
        return None
    t = get_theme_tokens(theme_mode)

    labels: List[str] = []
    values: List[float] = []
    colors: List[str] = []

    if res.prev_amount is not None:
        prev_lbl = (
            f"Previous ({rec.previous_bill.billing_period_end[:7]})"
            if (rec.previous_bill and rec.previous_bill.billing_period_end)
            else "Previous Cycle"
        )
        labels.append(prev_lbl)
        values.append(float(res.prev_amount))
        colors.append(t["secondary"])

    labels.append(f"Current ({rec.billing_month})")
    values.append(float(res.curr_amount))
    colors.append(t["primary"])

    fig = go.Figure(
        data=[
            go.Bar(
                x=labels,
                y=values,
                marker=dict(color=colors, cornerradius=5),
                width=0.45 if len(labels) == 2 else 0.32,
                text=[f"{res.currency} {v:,.2f}" for v in values],
                textposition="outside",
                cliponaxis=False,
                hovertemplate="<b>%{x}</b><br>Total Payable: "
                + res.currency
                + " %{y:,.2f}<extra></extra>",
            )
        ]
    )
    fig = _apply_editorial_layout(
        fig,
        title=f"Monthly Bill Amount ({res.currency})",
        yaxis_title=res.currency,
        theme_mode=theme_mode,
    )
    if values:
        fig.update_yaxes(range=[0, max(values) * 1.24])
    return fig


def build_consumption_comparison_chart(
    rec: BillRecord, theme_mode: str = "light"
) -> Optional[go.Figure]:
    """Build Current vs Previous consumption chart with daily-average hover info."""
    res = rec.result
    if res.curr_consumption is None:
        return None
    t = get_theme_tokens(theme_mode)

    labels: List[str] = []
    values: List[float] = []
    daily_notes: List[str] = []
    colors: List[str] = []

    if res.prev_consumption is not None:
        labels.append("Previous Cycle")
        values.append(float(res.prev_consumption))
        daily_notes.append(
            f"{res.daily_avg_prev:.1f} {res.unit}/day" if res.daily_avg_prev else "Cycle days N/A"
        )
        colors.append(t["secondary"])

    labels.append(f"Current ({rec.billing_month})")
    values.append(float(res.curr_consumption))
    daily_notes.append(
        f"{res.daily_avg_curr:.1f} {res.unit}/day" if res.daily_avg_curr else "Cycle days N/A"
    )
    colors.append(t["primary"])

    fig = go.Figure(
        data=[
            go.Bar(
                x=labels,
                y=values,
                marker=dict(color=colors, cornerradius=5),
                width=0.45 if len(labels) == 2 else 0.32,
                customdata=daily_notes,
                text=[f"{v:,.1f} {res.unit}" for v in values],
                textposition="outside",
                cliponaxis=False,
                hovertemplate="<b>%{x}</b><br>Consumption: %{y:,.1f} "
                + res.unit
                + "<br>Daily Avg: %{customdata}<extra></extra>",
            )
        ]
    )
    fig = _apply_editorial_layout(
        fig,
        title=f"Monthly Consumption ({res.unit})",
        yaxis_title=res.unit,
        theme_mode=theme_mode,
    )
    if values:
        fig.update_yaxes(range=[0, max(values) * 1.24])
    return fig


def build_charge_breakdown_chart(
    rec: BillRecord, theme_mode: str = "light"
) -> Optional[go.Figure]:
    """Build grouped charge breakdown chart when itemized charges exist."""
    res = rec.result
    if not res.charge_breakdown_curr:
        return None
    t = get_theme_tokens(theme_mode)

    categories = list(res.charge_breakdown_curr.keys())
    for k in res.charge_breakdown_prev:
        if k not in categories:
            categories.append(k)

    fig = go.Figure()
    if res.charge_breakdown_prev:
        fig.add_trace(
            go.Bar(
                name="Previous Cycle",
                x=categories,
                y=[res.charge_breakdown_prev.get(c, 0.0) for c in categories],
                marker=dict(color=t["secondary"], cornerradius=4),
                hovertemplate="<b>%{x}</b> (Previous)<br>"
                + res.currency
                + " %{y:,.2f}<extra></extra>",
            )
        )
    fig.add_trace(
        go.Bar(
            name=f"Current ({rec.billing_month})",
            x=categories,
            y=[res.charge_breakdown_curr.get(c, 0.0) for c in categories],
            marker=dict(color=t["primary"], cornerradius=4),
            hovertemplate="<b>%{x}</b> (Current)<br>"
            + res.currency
            + " %{y:,.2f}<extra></extra>",
        )
    )
    fig.update_layout(barmode="group")
    return _apply_editorial_layout(
        fig,
        title=f"Itemized Charge Breakdown ({res.currency})",
        yaxis_title=res.currency,
        theme_mode=theme_mode,
        height=330,
    )


def build_workspace_history_chart(
    selected_rec: BillRecord,
    all_records: List[BillRecord],
    theme_mode: str = "light",
) -> Optional[go.Figure]:
    """Compare same-currency bills available in the workspace without inventing data."""
    target_curr = selected_rec.result.currency
    matching = [
        r
        for r in reversed(all_records)
        if r.result.currency == target_curr
        and r.result.curr_amount is not None
        and r.current_bill.utility_type == selected_rec.current_bill.utility_type
    ]
    if len(matching) < 2:
        return None

    t = get_theme_tokens(theme_mode)
    x_labels = [
        f"{(r.current_bill.utility_provider or 'Bill')[:14]} · {r.billing_month}"
        for r in matching
    ]
    y_vals = [float(r.result.curr_amount or 0.0) for r in matching]
    bar_colors = [
        t["primary"] if r.bill_id == selected_rec.bill_id else t["secondary"]
        for r in matching
    ]

    fig = go.Figure(
        data=[
            go.Bar(
                x=x_labels,
                y=y_vals,
                marker=dict(color=bar_colors, cornerradius=4),
                hovertemplate="<b>%{x}</b><br>Total: "
                + target_curr
                + " %{y:,.2f}<extra></extra>",
            )
        ]
    )
    return _apply_editorial_layout(
        fig,
        title=f"Household Bills Comparison ({target_curr} · Same Currency Records)",
        yaxis_title=target_curr,
        theme_mode=theme_mode,
        height=310,
    )
