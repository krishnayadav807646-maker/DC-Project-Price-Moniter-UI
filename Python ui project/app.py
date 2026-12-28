import streamlit as st
import pandas as pd

from db import (
    setup_table,
    fetch_products,
    clean,
    simulates_price_changes,
    store_prices,
    backfill,
    delete_all_data,
    price_summary,
    category_summary,
    recent_alerts,
    price_history,
)
from alerts import check_alerts


st.set_page_config(page_title="Price Monitor", page_icon="📉", layout="wide")
st.title("Price Monitor")
st.caption("Track product prices, compare changes, and review price alerts.")

try:
    setup_table()
except Exception as exc:
    st.error(f"Database connection/setup failed: {exc}")
    st.stop()

st.sidebar.header("Actions")
simulate = st.sidebar.checkbox("Simulate price changes", value=True)
alert_percent = st.sidebar.slider("Alert threshold (%)", 1, 20, 2)

if st.sidebar.button("Fetch new prices", type="primary"):
    try:
        fresh = clean(fetch_products())
        if simulate:
            fresh = simulates_price_changes(fresh)
        saved = store_prices(fresh)
        messages = check_alerts(alert_percent)
        st.sidebar.success(f"Saved {saved} product prices. {len(messages)} alert(s).")
        for message in messages:
            st.sidebar.write(message)
        st.rerun()
    except Exception as exc:
        st.sidebar.error(f"Could not fetch/save prices: {exc}")

if st.sidebar.button("Add demo history (14 days)"):
    try:
        count = backfill(clean(fetch_products()), 14)
        st.sidebar.success(f"Added {count} demo price records.")
        st.rerun()
    except Exception as exc:
        st.sidebar.error(f"Could not add demo history: {exc}")

st.sidebar.divider()
confirm_delete = st.sidebar.checkbox("I want to delete all data")
if st.sidebar.button("Delete all data", disabled=not confirm_delete):
    try:
        delete_all_data()
        st.sidebar.success("All project data deleted.")
        st.rerun()
    except Exception as exc:
        st.sidebar.error(f"Delete failed: {exc}")

try:
    summary = price_summary()
    categories = category_summary()
    alerts = recent_alerts()
    history = price_history()
except Exception as exc:
    st.error(f"Could not load dashboard data: {exc}")
    st.stop()

if summary.empty:
    st.info("No price data yet. Use 'Fetch new prices' or 'Add demo history' in the sidebar.")
    st.stop()

c1, c2, c3 = st.columns(3)
c1.metric("Products tracked", len(summary))
c2.metric("Price records", len(history))
c3.metric("Alerts", len(alerts))

tab1, tab2, tab3, tab4 = st.tabs(
    ["Product Summary", "Price History", "Categories", "Alerts"]
)

with tab1:
    st.subheader("Latest product prices")
    st.dataframe(summary, use_container_width=True, hide_index=True)

with tab2:
    st.subheader("Price history")
    if not history.empty:
        names = history[["product_id", "name"]].drop_duplicates()
        selected = st.selectbox(
            "Choose a product",
            options=names["product_id"].tolist(),
            format_func=lambda value: names.loc[
                names["product_id"] == value, "name"
            ].iloc[0],
        )
        selected_history = history[history["product_id"] == selected].sort_values("checked_at")
        st.line_chart(selected_history, x="checked_at", y="price")
        st.dataframe(selected_history, use_container_width=True, hide_index=True)
    else:
        st.info("No price history available.")

with tab3:
    st.subheader("Category summary")
    if categories.empty:
        st.info("No category data available.")
    else:
        st.dataframe(categories, use_container_width=True, hide_index=True)
        st.bar_chart(categories, x="category", y="average_price")

with tab4:
    st.subheader("Recent price alerts")
    if alerts.empty:
        st.info("No alerts yet. Fetch prices at least twice to compare changes.")
    else:
        st.dataframe(alerts, use_container_width=True, hide_index=True)
