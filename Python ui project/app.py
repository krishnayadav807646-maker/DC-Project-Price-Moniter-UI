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
st.caption("Track product prices, compare changes and receive alerts.")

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
        st.sidebar.success(f"Demo history added for {count} products.")
        st.rerun()
    except Exception as exc:
        st.sidebar.error(f"Could not create demo history: {exc}")

st.sidebar.divider()
if st.sidebar.button("Delete all data"):
    st.session_state["confirm_delete"] = True

if st.session_state.get("confirm_delete", False):
    st.sidebar.warning("This will permanently delete all saved products, prices and alerts.")
    if st.sidebar.button("Confirm delete"):
        try:
            delete_all_data()
            st.session_state["confirm_delete"] = False
            st.sidebar.success("All project data deleted.")
            st.rerun()
        except Exception as exc:
            st.sidebar.error(f"Delete failed: {exc}")

try:
    summary = price_summary()
    history = price_history()
    categories = category_summary()
    alerts = recent_alerts()

    if not summary.empty:
        c1, c2, c3 = st.columns(3)
        c1.metric("Products tracked", len(summary))
        c2.metric("Price records", len(history))
        c3.metric("Alerts", len(alerts))

    tab1, tab2, tab3, tab4 = st.tabs(
        ["Product Summary", "Price History", "Categories", "Alerts"]
    )

    with tab1:
        st.subheader("Product prices")
        if summary.empty:
            st.info("No product data yet. Use 'Fetch new prices' from the sidebar.")
        else:
            st.dataframe(summary, use_container_width=True, hide_index=True)

    with tab2:
        st.subheader("Price history")
        if history.empty:
            st.info("No price history available.")
        else:
            st.dataframe(history, use_container_width=True, hide_index=True)
            chart_data = history.sort_values("checked_at")
            st.line_chart(chart_data, x="checked_at", y="price", color="title")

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
            st.info("No alerts generated yet.")
        else:
            st.dataframe(alerts, use_container_width=True, hide_index=True)

except Exception as exc:
    st.error(f"Could not load dashboard data: {exc}")
