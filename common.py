"""Shared data loading, filters and styling for the Signs of Growth app."""
from pathlib import Path

import pandas as pd
import streamlit as st

DATA_PATH = Path(__file__).parent / "data" / "permits_clean.parquet"
SOURCE_NOTE = (
    "Source: City of Mesa Open Data, Building Permits (Commercial, Residential and Signs), "
    "dataset dzpk-hxfb. Snapshot through Dec 14, 2026. 2026 is a partial year."
)

CATEGORY_COLORS = {"Sign": "#E4572E", "Commercial": "#2E86AB", "Residential": "#A5A5A5"}
DISTRICTS = [f"District {i}" for i in range(1, 7)] + ["Unassigned"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
PLOT_LAYOUT = dict(margin=dict(l=10, r=10, t=40, b=10), legend_title_text="", hovermode="x unified")


@st.cache_data(show_spinner="Loading Mesa permit data...")
def load_data():
    return pd.read_parquet(DATA_PATH)


def sidebar_filters(df):
    """Draw the shared sidebar and store the choices in session state."""
    st.sidebar.header("Filters")
    years = st.sidebar.slider(
        "Issued year", int(df["year"].min()), int(df["year"].max()),
        (int(df["year"].min()), int(df["year"].max())), key="years",
    )
    districts = st.sidebar.multiselect("Council district", DISTRICTS, default=DISTRICTS, key="districts")
    categories = st.sidebar.multiselect(
        "Permit type", list(CATEGORY_COLORS), default=["Sign"], key="categories",
        help="Most charts follow this filter. The comparison chart on Overview always shows all three types.",
    )
    st.sidebar.caption(SOURCE_NOTE)
    return years, districts, categories


def apply_filters(df, years, districts, categories=None):
    mask = df["year"].between(*years) & df["district"].isin(districts)
    if categories is not None:
        mask &= df["category"].isin(categories)
    return df[mask]


def require_rows(df):
    if df.empty:
        st.warning("No permits match these filters. Widen the year range or add a district or permit type.")
        st.stop()


def fmt_int(n):
    return f"{n:,.0f}"
