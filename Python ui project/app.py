import streamlit as st
import pandas as pd

from db import (
    setup_table, fetch_products, clean, simulates_price_changes,
    store_prices, backfill, delete_all_data, price_summary,
    category_summary, recent_alerts, price_history,
)
from alerts import check_alerts


st.set_page_config(
    page_title="Product Price Monitor",
    page_icon="🛒",
    layout="wide",
)

st.title("Product Price Monitor")
st.caption("Fetch product prices, track changes, and review your price history.")

# Database connection and schema check
try:
    setup_table()
except Exception as exc:
    st.error("Could not connect to MySQL.")
    st.code(str(exc))
    st.info(
        "Start MySQL Server and verify DB_HOST, DB_USER, DB_PASSWORD, and "
        "DB_NAME environment variables."
    )
    st.stop()


def load_dashboard_data():
    summary_df = price_summary()
    history_df = price_history()
    categories_df = category_summary()
    alerts_df = recent_alerts(100)

    if not history_df.empty:
        history_df["checked_at"] = pd.to_datetime(history_df["checked_at"])
        latest_df = (
            history_df.sort_values("checked_at")
            .drop_duplicates(subset=["title"], keep="last")
            [["title", "price", "checked_at"]]
            .rename(columns={"price": "current_price", "checked_at": "last_checked"})
        )
        summary_df = summary_df.merge(latest_df, on="title", how="left")
        summary_df["price_change"] = (
            summary_df["current_price"] - summary_df["average_price"]
        ).round(2)
    else:
        summary_df["current_price"] = pd.NA
        summary_df["last_checked"] = pd.NaT
        summary_df["price_change"] = pd.NA

    return summary_df, history_df, categories_df, alerts_df


# Sidebar actions
st.sidebar.header("Price update")
simulate = st.sidebar.checkbox(
    "Simulate price movement (demo)", value=False,
    help="Adds a small random change to fetched prices for testing alerts.",
)
alert_threshold = st.sidebar.number_input(
    "Alert threshold (%)", min_value=0.5, max_value=50.0,
    value=2.0, step=0.5,
)

if st.sidebar.button("Fetch latest prices", type="primary", use_container_width=True):
    try:
        with st.spinner("Fetching product prices..."):
            products = clean(fetch_products())
            if simulate:
                products = simulates_price_changes(products)
            saved = store_prices(products)
            generated_alerts = check_alerts(alert_threshold)
        st.sidebar.success(f"Saved {saved} product price checks.")
        if generated_alerts:
            st.sidebar.write(f"{len(generated_alerts)} alert(s) generated.")
        else:
            st.sidebar.info("Fetch completed. No new alerts.")
        st.rerun()
    except Exception as exc:
        st.sidebar.error(f"Price update failed: {exc}")

st.sidebar.divider()
st.sidebar.subheader("Demo data")
if st.sidebar.button("Add 14 days demo history", use_container_width=True):
    try:
        with st.spinner("Adding synthetic demo history..."):
            products = clean(fetch_products())
            inserted = backfill(products, 14)
        st.sidebar.success(f"Added {inserted} synthetic records.")
        st.rerun()
    except Exception as exc:
        st.sidebar.error(f"Could not add demo history: {exc}")

st.sidebar.divider()
st.sidebar.subheader("Data management")
confirm_delete = st.sidebar.checkbox("I understand this deletes all data")
if st.sidebar.button(
    "Delete all project data",
    disabled=not confirm_delete,
    use_container_width=True,
):
    try:
        delete_all_data()
        st.sidebar.success("All project data deleted.")
        st.rerun()
    except Exception as exc:
        st.sidebar.error(f"Delete failed: {exc}")

# Load and calculate dashboard data
try:
    summary, history, categories, alerts = load_dashboard_data()
except Exception as exc:
    st.error("Could not load dashboard data.")
    st.code(str(exc))
    st.stop()

# KPI row
tracked_count = int(summary["id"].nunique()) if not summary.empty else 0
check_count = int(summary["checks"].sum()) if not summary.empty else 0
alert_count = len(alerts)
latest_check = (
    history["checked_at"].max()
    if not history.empty
    else None
)

k1, k2, k3, k4 = st.columns(4)
k1.metric("Products tracked", f"{tracked_count:,}")
k2.metric("Price checks", f"{check_count:,}")
k3.metric("Recent alerts", f"{alert_count:,}")
k4.metric(
    "Last price check",
    latest_check.strftime("%d %b %Y, %I:%M %p") if latest_check is not None else "—",
)

st.divider()

# Product list and filters
st.subheader("Products")
if summary.empty:
    st.info("No products have been saved yet. Use 'Fetch latest prices' from the sidebar.")
else:
    filter_col1, filter_col2 = st.columns([2, 1])
    search_text = filter_col1.text_input("Search product", placeholder="Type a product name...")
    category_options = ["All categories"] + sorted(
        summary["category"].dropna().astype(str).unique().tolist()
    )
    selected_category = filter_col2.selectbox("Category", category_options)

    filtered = summary.copy()
    if search_text:
        filtered = filtered[
            filtered["title"].astype(str).str.contains(search_text, case=False, na=False)
        ]
    if selected_category != "All categories":
        filtered = filtered[filtered["category"] == selected_category]

    display_columns = [
        "title", "category", "current_price", "lowest_price",
        "highest_price", "average_price", "checks", "last_checked",
    ]
    display_columns = [col for col in display_columns if col in filtered.columns]
    display_products = filtered[display_columns].rename(columns={
        "title": "Product",
        "category": "Category",
        "current_price": "Current price",
        "lowest_price": "Lowest price",
        "highest_price": "Highest price",
        "average_price": "Average price",
        "checks": "Price checks",
        "last_checked": "Last checked",
    })
    st.dataframe(
        display_products,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Current price": st.column_config.NumberColumn(format="$%.2f"),
            "Lowest price": st.column_config.NumberColumn(format="$%.2f"),
            "Highest price": st.column_config.NumberColumn(format="$%.2f"),
            "Average price": st.column_config.NumberColumn(format="$%.2f"),
            "Last checked": st.column_config.DatetimeColumn(format="DD MMM YYYY, h:mm a"),
        },
    )

    csv_data = display_products.to_csv(index=False).encode("utf-8")
    st.download_button(
        "Download filtered products (CSV)",
        data=csv_data,
        file_name="price_monitor_products.csv",
        mime="text/csv",
    )
    st.caption(f"Showing {len(filtered)} of {len(summary)} products.")

st.divider()

# Price history
st.subheader("Price history")
if history.empty:
    st.info("No price history yet. Fetch prices or add demo history to view a chart.")
else:
    product_names = sorted(history["title"].dropna().unique().tolist())
    chosen_product = st.selectbox("Select product for price chart", product_names)
    product_history = history[history["title"] == chosen_product].sort_values("checked_at")
    chart_data = product_history.set_index("checked_at")[["price"]]
    st.line_chart(chart_data, y="price")
    st.dataframe(
        product_history.rename(columns={
            "title": "Product", "price": "Price", "checked_at": "Checked at"
        }),
        use_container_width=True,
        hide_index=True,
    )

st.divider()

# Category summary and alerts
left, right = st.columns(2)
with left:
    st.subheader("Category summary")
    if categories.empty:
        st.info("No category data available.")
    else:
        st.dataframe(
            categories.rename(columns={
                "category": "Category",
                "products": "Products",
                "average_price": "Average price",
            }),
            use_container_width=True,
            hide_index=True,
            column_config={
                "Average price": st.column_config.NumberColumn(format="$%.2f")
            },
        )
        chart_categories = categories.dropna(subset=["average_price"])
        if not chart_categories.empty:
            st.bar_chart(
                chart_categories.set_index("category")[["average_price"]]
            )

with right:
    st.subheader("Recent price alerts")
    if alerts.empty:
        st.info("No alerts recorded. Fetch prices more than once to compare changes.")
    else:
        st.dataframe(
            alerts.rename(columns={
                "title": "Product",
                "old_price": "Previous price",
                "new_price": "New price",
                "change_pct": "Change (%)",
                "created_at": "Alert time",
            }),
            use_container_width=True,
            hide_index=True,
            column_config={
                "Previous price": st.column_config.NumberColumn(format="$%.2f"),
                "New price": st.column_config.NumberColumn(format="$%.2f"),
                "Change (%)": st.column_config.NumberColumn(format="%.2f%%"),
                "Alert time": st.column_config.DatetimeColumn(format="DD MMM YYYY, h:mm a"),
            },
        )

st.caption(
    "Product data is fetched from Fake Store API. Demo history and simulated "
    "price movements are synthetic and are not real historical market prices."
)
