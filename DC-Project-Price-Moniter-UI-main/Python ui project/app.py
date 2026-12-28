import streamlit as st
import pandas as pd
from db import connection, fetch_data, delete_all_data, fill, clean
from db import setup_table, run_query, delete_all_data
from api_client import fetch_products, clean, simulates_price_changes, store_prices, backfill
from alerts import check_alerts
from reports import price_summary, category_summary, recent_alerts, price_history

st.set_page_config(page_title="price monitor", page_icon=" ", layout="wide")
st.title("price monitor")

setup_table()

st.sidebar.header("actions")
simulate = st.sidebar.checkbox("Simulate price changes", value=True)
alert_percent = st.sidebar.slider("Alert%", 1, 20, 2)

if st.sidebar.button("fetch new price"):
    raw = fetch_products()
    fresh = clean(raw)
    if simulate:
        fresh = simulates_price_changes(fresh)
    store_prices(fresh)
    msgs = check_alerts(alert_percent)
    st.sidebar.success(f"Saved {len(fresh)} prices. {len(msgs)} alert(s).")

    for m in msgs:
        st.sidebar.write(m)

if st.sidebar.button("add demo history (14 days)"):
    raw = fetch_products()
    backfill(clean(raw), 14)
    st.sidebar.success("Added 14 days history")

st.sidebar.divider()
sure = st.sidebar.checkbox("I want to delete all data")
if sure:
    delete_all_data()
    st.sidebar.warning("All data deleted")