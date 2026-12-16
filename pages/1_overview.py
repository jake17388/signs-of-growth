import pandas as pd
import plotly.express as px
import streamlit as st

from common import CATEGORY_COLORS, MONTHS, PLOT_LAYOUT, apply_filters, fmt_int, load_data, require_rows

SIGN = CATEGORY_COLORS["Sign"]
SIGN_LIGHT = "#F2B9A4"
LAST_FULL_YEAR = 2025  # data runs through Dec 14, 2026

df = load_data()
years, districts, categories = st.session_state["filters"]
f = apply_filters(df, years, districts, categories)

st.title("Signs of Growth")
st.markdown("**Commercial sign permit trends in Mesa, AZ.** When does sign work happen, and how does it compare to other construction?")
require_rows(f)

# KPI cards
closed = f[~f["is_open"]]
per_year = f.groupby("year").size()
c1, c2, c3, c4 = st.columns(4)
c1.metric("Sign permits issued", fmt_int(len(f)))
c2.metric("Median days, issued to final", fmt_int(closed["days_to_final"].median()))
c3.metric("Median days of city review", fmt_int(f["review_days"].median()), help="Application opened to permit issued")
last = min(years[1], LAST_FULL_YEAR)
if last in per_year.index:
    prior = per_year.get(last - 1)
    c4.metric(f"Sign permits in {last}", fmt_int(per_year[last]),
              delta=None if prior is None else f"{per_year[last] - prior:+,} vs. {last - 1}")
else:
    c4.metric("Sign permits per year", fmt_int(per_year.mean()), help="Average across the selected years")

# Monthly trend
st.subheader("Monthly sign permits")
monthly = f.groupby(pd.Grouper(key="issued", freq="MS")).size().rename("permits").reset_index()
smooth = st.toggle("Show 12-month rolling average", value=True)
if smooth:
    monthly["permits"] = monthly["permits"].rolling(12, min_periods=6).mean()
fig = px.line(monthly, x="issued", y="permits", color_discrete_sequence=[SIGN],
              labels={"issued": "", "permits": "Sign permits per month"})
fig.update_traces(hovertemplate="%{y:.1f} sign permits<extra></extra>")
fig.update_xaxes(hoverformat="%b %Y")
fig.update_layout(**PLOT_LAYOUT, showlegend=False)
st.plotly_chart(fig, width="stretch")

# Seasonality
st.subheader("Is there a busy season?")
st.caption("Sign permits issued in each calendar month, as a percent of an average month (100 = average). "
           "Full years only. Months 10% or more above average are highlighted.")
full_years = f[f["year"] <= LAST_FULL_YEAR]
if full_years.empty:
    st.info("Pick a range that includes a full year (2025 or earlier) to see seasonality.")
else:
    season = full_years.groupby("month").size().reindex(range(1, 13), fill_value=0).rename("permits").reset_index()
    season["index"] = season["permits"] / season["permits"].mean() * 100
    season["month_name"] = season["month"].map(lambda m: MONTHS[m - 1])
    season["busy"] = season["index"] >= 110
    fig = px.bar(season, x="month_name", y="index", text=season["index"].round(0).astype(int),
                 color="busy", color_discrete_map={True: SIGN, False: SIGN_LIGHT}, category_orders={"month_name": MONTHS},
                 labels={"month_name": "", "index": "Index (100 = average month)"})
    fig.add_hline(y=100, line_dash="dot", line_color="gray")
    fig.update_traces(textposition="outside", hovertemplate="%{x}: %{y:.0f}<extra></extra>")
    fig.update_layout(**{**PLOT_LAYOUT, "hovermode": "closest"}, showlegend=False)
    st.plotly_chart(fig, width="stretch")

# Benchmark against construction: the one chart that includes other permit types
st.subheader("Sign permits vs. construction overall")
st.caption("The only chart that includes commercial and residential building permits, as a benchmark for how busy "
           "construction is overall.")
all_types = apply_filters(df, years, districts)
yearly = all_types.groupby(["year", "category"], observed=True).size().unstack()
view = st.radio("View", ["Indexed to first year (=100)", "Sign permits per 100 commercial permits", "Raw counts"], horizontal=True)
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
    fig = px.bar(ratio, x="year", y="ratio", color_discrete_sequence=[SIGN],
                 labels={"year": "", "ratio": "Sign permits per 100 commercial permits"})
    hover = "%{y:.1f} sign permits per 100 commercial<extra></extra>"
fig.update_traces(hovertemplate=hover)
fig.update_layout(**PLOT_LAYOUT)
st.plotly_chart(fig, width="stretch")
st.caption(f"{yearly.index.max()} is a partial year if it is 2026 (data through Dec 14).")

with st.expander("Download the filtered sign permits"):
    st.download_button("Download CSV", f.drop(columns=["description"]).to_csv(index=False), "mesa_sign_permits.csv", "text/csv")
