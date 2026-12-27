import streamlit as st
import pandas as pd

from db import (
    setup_table, fetch_products, clean, simulates_price_changes,
    store_prices, backfill, delete_all_data, price_summary,
    category_summary, recent_alerts, price_history
)
from alerts import check_alerts


st.set_page_config(page_title="Price Monitor", page_icon="📉", layout="wide")
st.title("🛍️ Product Price Monitor")
st.caption("Track product prices, compare changes, and review alerts.")

try:
    setup_table()
except Exception as exc:
    st.error(f"Could not connect to MySQL: {exc}")
    st.info(
        "Check that MySQL Server is running and set DB_HOST, DB_USER, "
        "DB_PASSWORD, and DB_NAME if your local settings differ."
    )
    st.stop()

st.sidebar.header("Actions")
simulate = st.sidebar.checkbox("Simulate price movement (demo)", value=True)
alert_percent = st.sidebar.slider("Alert threshold (%)", 1, 20, 2)

if st.sidebar.button("Fetch latest prices", use_container_width=True):
    try:
        products = clean(fetch_products())
        if simulate:
            products = simulates_price_changes(products)
        saved = store_prices(products)
        messages = check_alerts(alert_percent)
        st.sidebar.success(f"Saved {saved} product prices.")
        for message in messages:
            st.sidebar.write(message)
    except Exception as exc:
        st.sidebar.error(f"Price update failed: {exc}")

if st.sidebar.button("Add demo history (14 days)", use_container_width=True):
    try:
        products = clean(fetch_products())
        inserted = backfill(products, 14)
        st.sidebar.success(f"Added {inserted} synthetic history records.")
    except Exception as exc:
        st.sidebar.error(f"Could not add demo history: {exc}")

st.sidebar.divider()
confirm_delete = st.sidebar.checkbox("I understand this deletes all project data")
if st.sidebar.button(
    "Delete all data", disabled=not confirm_delete, use_container_width=True
):
    try:
        delete_all_data()
        st.sidebar.success("Project data deleted.")
        st.rerun()
    except Exception as exc:
        st.sidebar.error(f"Delete failed: {exc}")

try:
    summary = price_summary()
    history = price_history()
    categories = category_summary()
    alerts = recent_alerts(30)

    total_products = int(summary["id"].nunique()) if not summary.empty else 0
    total_checks = int(summary["checks"].sum()) if not summary.empty else 0
    col1, col2, col3 = st.columns(3)
    col1.metric("Products tracked", total_products)
    col2.metric("Price checks", total_checks)
    col3.metric("Recent alerts", len(alerts))

    tab1, tab2, tab3, tab4 = st.tabs(
        ["Product Summary", "Price History", "Categories", "Alerts"]
    )

    with tab1:
        st.subheader("Product price summary")
        if summary.empty:
            st.info("No price data yet. Use 'Fetch latest prices' in the sidebar.")
        else:
            st.dataframe(summary, use_container_width=True, hide_index=True)

    with tab2:
        st.subheader("Price history")
        if history.empty:
            st.info("No price history available yet.")
        else:
            selected = st.selectbox(
                "Choose a product", sorted(history["title"].dropna().unique())
            )
            product_history = history[history["title"] == selected].copy()
            product_history = product_history.sort_values("checked_at")
            st.line_chart(product_history.set_index("checked_at")["price"])
            st.dataframe(product_history, use_container_width=True, hide_index=True)

    with tab3:
        st.subheader("Category overview")
        if categories.empty:
            st.info("No category data available.")
        else:
            st.dataframe(categories, use_container_width=True, hide_index=True)
            chart_data = categories.dropna(subset=["average_price"])
            if not chart_data.empty:
                st.bar_chart(chart_data.set_index("category")["average_price"])

    with tab4:
        st.subheader("Recent price alerts")
        if alerts.empty:
            st.info("No alerts yet. Fetch prices more than once to compare changes.")
        else:
            st.dataframe(alerts, use_container_width=True, hide_index=True)

except Exception as exc:
    st.error(f"Could not load dashboard data: {exc}")
