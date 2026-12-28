import pandas as pd
import streamlit as st

from db import delete_all_data, fetch_data, run_query, setup_table, store_prices

st.set_page_config(page_title="Price Monitor", page_icon="📊", layout="wide")
st.title("📊 Price Monitor")
st.caption("Track 75 demo products across electronics, groceries, appliances and more. Sample INR prices are simulated for testing, not live retailer prices.")

try:
    setup_table()
except Exception as exc:
    st.error(f"Database connection/setup failed: {exc}")
    st.info(
        "Render → Environment में TIDB_HOST, TIDB_USER, TIDB_PASSWORD "
        "और TIDB_DATABASE set करें. TIDB_PORT optional है (default 4000)."
    )
    st.stop()

# Automatically seed the database with the sample products used by this project
# when the TiDB tables are empty, so the dashboard is populated on first launch.
try:
    product_count = run_query("SELECT COUNT(*) AS total FROM products")
    if not product_count or int(product_count[0]["total"]) == 0:
        initial_products = fetch_data()
        initial_saved = store_prices(initial_products)
        st.sidebar.success(f"Initial setup: saved {initial_saved} sample product prices.")
except Exception as seed_error:
    st.warning(f"Automatic initial data load could not complete: {seed_error}. Use 'Fetch latest prices' in the sidebar to retry.")

st.sidebar.header("Actions")
alert_percent = st.sidebar.slider("Alert threshold (%)", 1, 50, 5)

if st.sidebar.button("Fetch latest prices", type="primary"):
    try:
        products = fetch_data()
        saved = store_prices(products)
        st.sidebar.success(f"Saved {saved} product prices.")
        st.rerun()
    except Exception as exc:
        st.sidebar.error(f"Could not fetch/save prices: {exc}")

st.subheader("Overview")
try:
    rows = run_query("""
        SELECT p.id, p.title, p.category,
               h.price, h.checked_at
        FROM products p
        JOIN (
            SELECT product_id, MAX(id) AS latest_id
            FROM price_history
            GROUP BY product_id
        ) latest_ids ON latest_ids.product_id = p.id
        JOIN price_history h ON h.id = latest_ids.latest_id
        ORDER BY p.id
    """)
    latest = pd.DataFrame(rows)

    history = pd.DataFrame(run_query("""
        SELECT product_id, name, price, checked_at
        FROM price_history
        ORDER BY checked_at DESC, id DESC
        LIMIT 500
    """))

    if latest.empty:
        st.info("No price data yet. Click 'Fetch latest prices' in the sidebar.")
    else:
        c1, c2, c3 = st.columns(3)
        c1.metric("Products tracked", len(latest))
        c2.metric("Categories", latest["category"].nunique())
        c3.metric("Price records", len(history))

        st.subheader("Latest product prices")
        st.dataframe(latest, use_container_width=True, hide_index=True)

        if not history.empty:
            st.subheader("Price history")
            selected = st.selectbox(
                "Select product",
                options=sorted(history["name"].dropna().unique().tolist()),
            )
            product_history = history[history["name"] == selected].sort_values("checked_at")
            st.line_chart(product_history, x="checked_at", y="price")
            st.dataframe(product_history, use_container_width=True, hide_index=True)

        st.subheader("Price change alerts")
        changes = []
        for product in latest.to_dict("records"):
            past = run_query(
                """SELECT price, checked_at FROM price_history
                   WHERE product_id=%s
                   ORDER BY checked_at DESC, id DESC LIMIT 2""",
                (int(product["id"]),),
            )
            if len(past) == 2:
                new_price = float(past[0]["price"])
                old_price = float(past[1]["price"])
                if old_price:
                    pct = ((new_price - old_price) / old_price) * 100
                    if abs(pct) >= alert_percent:
                        changes.append({
                            "Product": product["title"],
                            "Previous price": old_price,
                            "Latest price": new_price,
                            "Change (%)": round(pct, 2),
                            "Status": "Price drop" if pct < 0 else "Price rise",
                        })
        if changes:
            st.dataframe(pd.DataFrame(changes), use_container_width=True, hide_index=True)
        else:
            st.caption(f"No changes above {alert_percent}% found in the latest two records.")
except Exception as exc:
    st.error(f"Could not load dashboard data: {exc}")

st.sidebar.divider()
with st.sidebar.expander("Danger zone"):
    confirm_delete = st.checkbox("I understand: delete all saved data")
    if st.button("Delete all data", disabled=not confirm_delete):
        try:
            delete_all_data()
            st.success("All saved data deleted.")
            st.rerun()
        except Exception as exc:
            st.error(f"Delete failed: {exc}")
