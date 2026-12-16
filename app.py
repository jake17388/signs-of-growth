"""Signs of Growth: Commercial Sign Permit Trends in Mesa, AZ.

Run locally:  streamlit run app.py
"""
import streamlit as st

from common import load_data, sidebar_filters

st.set_page_config(page_title="Signs of Growth", page_icon="🪧", layout="wide")

df = load_data()
st.session_state["filters"] = sidebar_filters(df)

pages = [
    st.Page("pages/1_overview.py", title="Overview & Trends", icon="📈", default=True),
    st.Page("pages/2_where.py", title="Where Sign Work Happens", icon="🗺️"),
    st.Page("pages/3_timelines.py", title="Permit Timelines", icon="⏱️"),
]
st.navigation(pages).run()
