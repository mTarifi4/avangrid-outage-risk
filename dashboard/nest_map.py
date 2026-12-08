"""Streamlit map of outages and confirmed osprey nests.

Run from the repository root: streamlit run dashboard/nest_map.py
"""

from pathlib import Path

import streamlit as st
import pandas as pd
import folium
from streamlit_folium import st_folium
from folium.plugins import MarkerCluster

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
APP_TITLE = 'Outages'
APP_SUB_TITLE = 'Confirmed Ospreys Nests'


def display_map(df, df_nest):
    df = df.dropna(subset=['faultlatitude', 'faultlongitude'])
    #Initialize the map centered around the mean of latitudes and longitudes
    ma = folium.Map(location=[df['faultlatitude'].mean(), df['faultlongitude'].mean()], zoom_start=7)

    # Creating a Marker Cluster
    marker_cluster = MarkerCluster().add_to(ma)

    for _,row in df.iterrows():
        folium.Marker(location=[row['faultlatitude'],row['faultlongitude']], 
                      popup=row['Division'],
                      icon=None).add_to(marker_cluster)
        
    for _,row in df_nest.iterrows():
        folium.Marker(location=[row['faultlatitude'], row['faultlongitude']],
                      popup=row['Town'],
                      icon=folium.Icon(color='red',icon='info-sign')
                      ).add_to(ma)
    
    st_map = st_folium(ma, width=700, height=450)

    return st_map

def main():
    st.set_page_config(APP_TITLE)
    st.title(APP_TITLE)
    st.caption(APP_SUB_TITLE)

    df_outages = pd.read_excel(DATA_DIR / 'Osprey Data, Confirmed Nests as of 8.2.2023.xlsx')
    df_nests = pd.read_csv(DATA_DIR / 'confirmed_osprey_nests.csv')
    display_map(df_outages, df_nests)


if __name__ == "__main__":
    main()
