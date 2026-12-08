"""Streamlit explorer for all outages, filtered by month, operating company and cause.

Run from the repository root: streamlit run dashboard/outage_dashboard.py
"""

from pathlib import Path

import streamlit as st
import pandas as pd
import folium
from streamlit_folium import st_folium

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
APP_TITLE = "Outages"


def display_time_filters(df):
    year_list = list(df["YYYYMM"].unique())
    year_list.sort()
    year = st.sidebar.selectbox("YYYYMM", year_list, len(year_list) - 1)
    st.header(f"{year}")
    return year


def display_opco_filters(df):
    opco = list(df["OPCO"].unique())
    opco = st.sidebar.selectbox("Operating Company", opco, len(opco) - 1)
    st.header(f"{opco}")
    return opco


def main_cause_filters(df):
    cause = list(df["Mod_PSC_Cause"].unique())
    cause = st.sidebar.selectbox("Cause Classification", cause, len(cause) - 1)
    st.header(f"{cause}")
    return cause


def display_outage_facts(df, year, opco, main_cause, title):
    df = df[df["YYYYMM"] == year]
    df = df[df["OPCO"] == opco]
    outage_count = len(df)
    df = df[df["Mod_PSC_Cause"] == main_cause]
    # df.drop_duplicates(inplace=True)
    count = len(df)
    if title == "Count":
        st.metric(title, count)
    if title == "Outages in":
        full_title = "All Outages in " + year
        st.metric(full_title, outage_count)
    if title == "Percentage":
        st.metric(title, "{:.0%}".format(count / outage_count))


def display_map(df, year, opco, main_cause):
    df = df[df["YYYYMM"] == year]
    df = df[df["OPCO"] == opco]
    df = df[df["Mod_PSC_Cause"] == main_cause]

    map = folium.Map(
        location=[38, -96.5],
        zoom_start=4,
        scrollWheelZoom=False,
        tiles="CartoDB positron"
    )
    st_map = st_folium(map, width=700, height=450)

    # return st_map


def main():
    st.set_page_config(APP_TITLE)
    st.title(APP_TITLE)
    # st.caption(APP_SUB_TITLE)

    # Load Data
    df = pd.read_csv(DATA_DIR / "outage_parsed.csv")

    year = display_time_filters(df)
    opco = display_opco_filters(df)
    main_cause = main_cause_filters(df)

    display_map(df, year, opco, main_cause)

    # Display Metrics
    st.subheader(f"Outage in {opco} due to {main_cause}")

    col1, col2, col3 = st.columns(3)
    with col1:
        display_outage_facts(df, year, opco, main_cause, "Count")
    with col2:
        display_outage_facts(df, year, opco, main_cause, "Outages in")
    with col3:
        display_outage_facts(df, year, opco, main_cause, "Percentage")


if __name__ == "__main__":
    main()
