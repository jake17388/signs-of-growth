import pandas as pd
import plotly.express as px
import streamlit as st

from common import CATEGORY_COLORS, MONTHS, PLOT_LAYOUT, apply_filters, fmt_int, load_data, require_rows

df = load_data()
years, districts, categories = st.session_state["filters"]
f = apply_filters(df, years, districts, categories)

st.title("Signs of Growth")
st.markdown("**Commercial sign permit trends in Mesa, AZ.** When does sign work happen, and how does it compare to other construction?")
require_rows(f)

# KPI cards
closed = f[~f["is_open"]]
c1, c2, c3, c4 = st.columns(4)
c1.metric("Permits issued", fmt_int(len(f)))
c2.metric("Median days, issued to final", fmt_int(closed["days_to_final"].median()))
c3.metric("Finaled", f"{(~f['is_open']).mean():.0%}", help="Share of permits with a final inspection date")
c4.metric("Still open", fmt_int(f["is_open"].sum()), help="No final inspection date yet")

# Monthly trend
st.subheader("Monthly permit volume")
monthly = (
    f.groupby([pd.Grouper(key="issued", freq="MS"), "category"], observed=True)
    .size().rename("permits").reset_index()
)
smooth = st.toggle("Show 12-month rolling average", value=True)
if smooth:
    monthly["permits"] = monthly.groupby("category", observed=True)["permits"].transform(lambda s: s.rolling(12, min_periods=6).mean())
fig = px.line(monthly, x="issued", y="permits", color="category", color_discrete_map=CATEGORY_COLORS,
              labels={"issued": "", "permits": "Permits per month"})
fig.update_traces(hovertemplate="%{fullData.name}: %{y:.1f} permits<extra></extra>")
fig.update_xaxes(hoverformat="%b %Y")
fig.update_layout(**PLOT_LAYOUT)
st.plotly_chart(fig, width="stretch")

# Seasonality
st.subheader("Is there a busy season?")
st.caption("Average permits issued in each calendar month, as a percent of a typical month (100 = average). Full years only.")
full_years = f[f["year"] < 2026]
if full_years.empty:
    st.info("Pick a range that includes a full year (2025 or earlier) to see seasonality.")
else:
    season = full_years.groupby(["category", "month"], observed=True).size().rename("permits").reset_index()
    season["index"] = season["permits"] / season.groupby("category", observed=True)["permits"].transform("mean") * 100
    season["month_name"] = season["month"].map(lambda m: MONTHS[m - 1])
    fig = px.bar(season, x="month_name", y="index", color="category", barmode="group",
                 color_discrete_map=CATEGORY_COLORS, category_orders={"month_name": MONTHS},
                 labels={"month_name": "", "index": "Index (100 = average month)"})
    fig.add_hline(y=100, line_dash="dot", line_color="gray")
    fig.update_traces(hovertemplate="%{fullData.name}: %{y:.0f}<extra></extra>")
    fig.update_layout(**PLOT_LAYOUT)
    st.plotly_chart(fig, width="stretch")

# Comparison across permit types (ignores the permit type filter)
st.subheader("Sign permits vs. commercial and residential construction")
all_types = apply_filters(df, years, districts)
yearly = all_types.groupby(["year", "category"], observed=True).size().unstack()
view = st.radio("View", ["Indexed to first year (=100)", "Raw counts", "Sign permits per 100 commercial permits"], horizontal=True)
hover = "%{fullData.name}: %{y:,.0f} permits<extra></extra>"
if view == "Raw counts":
    fig = px.line(yearly.reset_index().melt("year", value_name="permits"), x="year", y="permits", color="category",
                  color_discrete_map=CATEGORY_COLORS, markers=True, labels={"year": "", "permits": "Permits issued"})
elif view.startswith("Indexed"):
    idx = yearly / yearly.iloc[0] * 100
    fig = px.line(idx.reset_index().melt("year", value_name="index"), x="year", y="index", color="category",
                  color_discrete_map=CATEGORY_COLORS, markers=True,
                  labels={"year": "", "index": f"Index ({yearly.index[0]} = 100)"})
    fig.add_hline(y=100, line_dash="dot", line_color="gray")
    hover = "%{fullData.name}: %{y:.0f}<extra></extra>"
else:
    ratio = (yearly["Sign"] / yearly["Commercial"] * 100).rename("ratio").reset_index()
    fig = px.bar(ratio, x="year", y="ratio", color_discrete_sequence=[CATEGORY_COLORS["Sign"]],
                 labels={"year": "", "ratio": "Sign permits per 100 commercial permits"})
    hover = "%{y:.1f} sign permits per 100 commercial<extra></extra>"
fig.update_traces(hovertemplate=hover)
fig.update_layout(**PLOT_LAYOUT)
st.plotly_chart(fig, width="stretch")
st.caption(f"{yearly.index.max()} is a partial year if it is 2026 (data through Dec 14).")

with st.expander("Download the filtered data"):
    st.download_button("Download CSV", f.drop(columns=["description"]).to_csv(index=False), "mesa_permits_filtered.csv", "text/csv")
