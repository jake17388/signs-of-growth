import pandas as pd
import plotly.express as px
import pydeck as pdk
import streamlit as st

from common import CATEGORY_COLORS, DISTRICTS, PLOT_LAYOUT, apply_filters, fmt_int, load_data, require_rows

MAX_MAP_POINTS = 15_000
MESA = {"latitude": 33.395, "longitude": -111.74, "zoom": 10.3}
POINT_COLORS = {
    "district": {"District 1": "#1F77B4", "District 2": "#FF7F0E", "District 3": "#2CA02C", "District 4": "#D62728",
                 "District 5": "#9467BD", "District 6": "#8C564B", "Unassigned": "#7F7F7F"},
    "category": CATEGORY_COLORS,
    "state": {"Finaled": "#2E86AB", "Open": "#E4572E"},
}


def rgb(hex_color):
    return [int(hex_color[i:i + 2], 16) for i in (1, 3, 5)]

df = load_data()
years, districts, categories = st.session_state["filters"]
f = apply_filters(df, years, districts, categories)

st.title("Where sign work happens")
require_rows(f)

# Map
st.subheader("Permit locations")
pts = f.dropna(subset=["lat", "lon"])
color_by = st.radio("Color points by", ["Council district", "Permit type", "Open or finaled"], horizontal=True)
pts = pts.assign(state=pts["is_open"].map({True: "Open", False: "Finaled"}))
color_col = {"Council district": "district", "Permit type": "category", "Open or finaled": "state"}[color_by]
if len(pts) > MAX_MAP_POINTS:
    st.caption(f"Showing a random {MAX_MAP_POINTS:,} of {len(pts):,} permits to keep the map fast.")
    pts = pts.sample(MAX_MAP_POINTS, random_state=1)
colors = POINT_COLORS[color_col]
shown = [k for k in colors if k in set(pts[color_col].astype(str))]
st.markdown("  ".join(f'<span style="color:{colors[k]};font-size:20px">●</span> {k}' for k in shown), unsafe_allow_html=True)
map_df = pd.DataFrame({
    "lat": pts["lat"], "lon": pts["lon"],
    "color": pts[color_col].astype(str).map(lambda v: rgb(colors.get(v, "#7F7F7F"))),
    "address": pts["address"].fillna("No address").astype(str),
    "permit": pts["permit_number"].astype(str),
    "issued": pts["issued"].dt.strftime("%b %d, %Y"),
    "contractor": pts["contractor"].fillna("Contractor not listed").astype(str),
    "group": pts[color_col].astype(str),
    "description": pts["description"].fillna("").astype(str),
})
layer = pdk.Layer("ScatterplotLayer", data=map_df, get_position=["lon", "lat"], get_fill_color="color",
                  get_radius=70, radius_min_pixels=3, radius_max_pixels=9, opacity=0.75, pickable=True)
deck = pdk.Deck(
    layers=[layer], initial_view_state=pdk.ViewState(**MESA), map_provider="carto", map_style="light",
    tooltip={"html": "<b>{address}</b><br/>{permit} · issued {issued}<br/>{contractor}<br/>{group}<br/><i>{description}</i>",
             "style": {"fontSize": "13px", "maxWidth": "360px"}},
)
st.pydeck_chart(deck, height=560)

# District bar
left, right = st.columns(2)
with left:
    st.subheader("Permits by council district")
    by_d = f.groupby(["district", "category"], observed=True).size().rename("permits").reset_index()
    fig = px.bar(by_d, x="permits", y="district", color="category", orientation="h",
                 color_discrete_map=CATEGORY_COLORS, category_orders={"district": DISTRICTS},
                 labels={"permits": "Permits issued", "district": ""})
    fig.update_layout(**{**PLOT_LAYOUT, "hovermode": "closest"})
    st.plotly_chart(fig, width="stretch")

# Sign mix and contractors only make sense for sign permits
signs = f[f["category"] == "Sign"]
with right:
    st.subheader("What's being installed")
    if signs.empty:
        st.info("Add Sign to the permit type filter to see sign details.")
    else:
        mix = (signs[["illuminated", "channel_letters", "led", "monument", "cabinet"]].mean() * 100).rename("share").reset_index()
        mix["index"] = mix["index"].map({"illuminated": "Illuminated", "channel_letters": "Channel letters", "led": "LED mentioned",
                                         "monument": "Monument sign", "cabinet": "Cabinet sign"})
        fig = px.bar(mix.sort_values("share"), x="share", y="index", orientation="h",
                     color_discrete_sequence=[CATEGORY_COLORS["Sign"]], text_auto=".0f",
                     labels={"share": "% of sign permits mentioning it", "index": ""})
        fig.update_layout(**{**PLOT_LAYOUT, "hovermode": "closest"})
        st.plotly_chart(fig, width="stretch")
        st.caption("Found by searching each permit's description of work. One permit can mention several.")

# Contractors
if not signs.empty:
    st.subheader("Who pulls the sign permits")
    top_n = st.slider("Number of contractors", 5, 25, 12)
    counts = signs["contractor"].value_counts()
    highlight = st.selectbox("Highlight a contractor", counts.index[:100],
                             index=list(counts.index[:100]).index("SUMMITWEST SIGNS") if "SUMMITWEST SIGNS" in counts.index[:100] else 0)
    top = counts.head(top_n).rename("permits").reset_index()
    top["highlight"] = top["contractor"].eq(highlight).map({True: highlight, False: "Other contractors"})
    fig = px.bar(top.iloc[::-1], x="permits", y="contractor", color="highlight", orientation="h",
                 color_discrete_map={highlight: CATEGORY_COLORS["Sign"], "Other contractors": "#BBBBBB"},
                 labels={"permits": "Sign permits", "contractor": ""}, height=max(350, 28 * top_n))
    fig.update_layout(**{**PLOT_LAYOUT, "hovermode": "closest"}, yaxis={"categoryorder": "total ascending"})
    st.plotly_chart(fig, width="stretch")
    rank = list(counts.index).index(highlight) + 1
    st.caption(f"{highlight}: {fmt_int(counts[highlight])} permits, rank #{rank} of {fmt_int(counts.size)} contractors "
               f"({counts[highlight] / counts.sum():.1%} of sign permits with a named contractor).")
