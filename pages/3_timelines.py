import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from common import CATEGORY_COLORS, PLOT_LAYOUT, apply_filters, fmt_int, load_data, require_rows

HIST_CAP = 730  # days shown on the histogram

df = load_data()
years, districts, categories = st.session_state["filters"]
f = apply_filters(df, years, districts, categories)

st.title("Permit timelines")
st.markdown("How long from **application** to **permit issued** (city review), and from **issued** to **final inspection** (build, install and inspect)?")
require_rows(f)

closed = f.dropna(subset=["days_to_final"])
c1, c2, c3, c4 = st.columns(4)
c1.metric("Median review days", fmt_int(f["review_days"].median()), help="Application opened to permit issued")
c2.metric("Median days, issued to final", fmt_int(closed["days_to_final"].median()))
c3.metric("Finaled within 90 days", f"{(closed['days_to_final'] <= 90).mean():.0%}" if len(closed) else "n/a",
          help="Of permits that have been finaled")
c4.metric("Open over 1 year", fmt_int((f["is_open"] & (f["issued"] < f["issued"].max() - pd.Timedelta(days=365))).sum()))

# Histogram
st.subheader("Days from issued to final inspection")
over = (closed["days_to_final"] > HIST_CAP).sum()
fig = px.histogram(closed[closed["days_to_final"] <= HIST_CAP], x="days_to_final", color="category", nbins=73,
                   color_discrete_map=CATEGORY_COLORS, barmode="overlay", opacity=0.75,
                   labels={"days_to_final": "Days from issued to final", "count": "Permits"})
median = closed["days_to_final"].median()
fig.add_vline(x=median, line_dash="dash", annotation_text=f"Median {median:.0f} days")
fig.update_layout(**{**PLOT_LAYOUT, "hovermode": "closest"}, yaxis_title="Permits")
st.plotly_chart(fig, width="stretch")
st.caption(f"{fmt_int(over)} finaled permits ({over / max(len(closed), 1):.0%}) took longer than {HIST_CAP} days and are not shown.")

# By year
st.subheader("Has it gotten faster?")
by_year = f.groupby("year").agg(review=("review_days", "median"), to_final=("days_to_final", "median")).reset_index()
fig = go.Figure()
fig.add_scatter(x=by_year["year"], y=by_year["review"], name="Application to issued (review)", mode="lines+markers", line_color="#2E86AB")
fig.add_scatter(x=by_year["year"], y=by_year["to_final"], name="Issued to final", mode="lines+markers", line_color="#E4572E")
if by_year["year"].max() >= 2025:
    fig.add_vrect(x0=2024.5, x1=by_year["year"].max() + 0.5, fillcolor="gray", opacity=0.12, line_width=0,
                  annotation_text="Still closing out", annotation_position="top left")
fig.update_layout(**PLOT_LAYOUT, yaxis_title="Median days", xaxis_range=[by_year["year"].min() - 0.5, by_year["year"].max() + 0.5],
                  legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0))
st.plotly_chart(fig, width="stretch")
st.caption("Medians by year the permit was issued. Recent years look faster for issued-to-final partly because slow permits are still open.")

left, right = st.columns(2)
with left:
    st.subheader("Median days by permit type")
    all_types = apply_filters(df, years, districts)
    comp = all_types.groupby("category", observed=True).agg(
        review=("review_days", "median"), to_final=("days_to_final", "median")).reset_index()
    comp = comp.melt("category", var_name="stage", value_name="days")
    comp["stage"] = comp["stage"].map({"review": "Application to issued", "to_final": "Issued to final"})
    fig = px.bar(comp, x="category", y="days", color="stage", barmode="group", text_auto=".0f",
                 color_discrete_sequence=["#2E86AB", "#E4572E"], labels={"category": "", "days": "Median days"})
    fig.update_layout(**{**PLOT_LAYOUT, "hovermode": "closest"})
    st.plotly_chart(fig, width="stretch")

with right:
    st.subheader("Permits not yet finaled")
    open_p = f[f["is_open"]].sort_values("issued", ascending=False)[["permit_number", "category", "issued", "status", "address", "contractor"]]
    st.dataframe(open_p.head(200), hide_index=True, width="stretch", height=380,
                 column_config={"issued": st.column_config.DateColumn("Issued", format="MMM D, YYYY")})
    st.caption(f"{fmt_int(len(open_p))} permits in this filter, newest first. Most from before 2018 expired without a final inspection; the city's newer permit system (2017 on) rarely leaves a permit in this state.")
