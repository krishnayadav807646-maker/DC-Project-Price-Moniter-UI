import streamlit as st
import pandas as pd

from db import connection, fetch_data, fill, delete_all_data


st.set_page_config(page_title="Price Monitor", page_icon="📉", layout="wide")
st.title("Price Monitor")

st.sidebar.title("Settings")
if st.sidebar.button("Fill Data"):
    conn, cur = connection()
    try:
        products = fetch_data()
        fill(conn, cur, products)
        st.sidebar.success(f"Saved price history for {len(products)} products.")
    except Exception as exc:
        conn.rollback()
        st.sidebar.error(f"Could not fill data: {exc}")
    finally:
        cur.close()
        conn.close()

if st.sidebar.button("Delete"):
    try:
        delete_all_data()
        st.sidebar.success("All data deleted.")
        st.rerun()
    except Exception as exc:
        st.sidebar.error(f"Delete failed: {exc}")

try:
    conn, cur = connection()
    cur.execute(
        """SELECT ph.product_id, ph.name, ph.price, ph.checked_at,
                  p.category
           FROM price_history ph
           LEFT JOIN products p ON p.product_id=ph.product_id
           ORDER BY ph.checked_at DESC, ph.id DESC"""
    )
    records = cur.fetchall()
    cur.close()
    conn.close()
    history = pd.DataFrame(records)

    if history.empty:
        st.info("No price history yet. Click 'Fill Data' in the sidebar.")
        st.stop()

    latest = history.sort_values(["product_id", "checked_at"]).groupby(
        "product_id", as_index=False
    ).tail(2)
    changes = []
    for product_id, group in latest.groupby("product_id"):
        group = group.sort_values("checked_at")
        if len(group) < 2:
            continue
        old_price = float(group.iloc[0]["price"])
        new_price = float(group.iloc[1]["price"])
        if old_price == 0:
            continue
        change = ((new_price - old_price) / old_price) * 100
        changes.append({
            "product_id": product_id,
            "title": group.iloc[-1]["name"],
            "category": group.iloc[-1]["category"],
            "old_price": old_price,
            "new_price": new_price,
            "change_percent": round(change, 2),
        })

    change_df = pd.DataFrame(changes)
    tab1, tab2, tab3 = st.tabs(
        ["Decreased table", "Increased table", "Category summary"]
    )

    with tab1:
        threshold = st.sidebar.slider("Decreased %", -20, 0, -2)
        decreased = change_df[change_df["change_percent"] <= threshold] if not change_df.empty else change_df
        st.dataframe(decreased, use_container_width=True, hide_index=True)

    with tab2:
        threshold = st.sidebar.slider("Increased %", 0, 20, 2)
        increased = change_df[change_df["change_percent"] >= threshold] if not change_df.empty else change_df
        st.dataframe(increased, use_container_width=True, hide_index=True)

    with tab3:
        if change_df.empty:
            st.info("At least two price records per product are needed for category changes.")
        else:
            totals = change_df.groupby("category", dropna=False)["change_percent"].mean().reset_index()
            totals = totals.sort_values("change_percent")
            st.dataframe(totals, use_container_width=True, hide_index=True)
            st.bar_chart(totals, x="category", y="change_percent")
            for _, row in totals[totals["change_percent"] < 0].iterrows():
                st.write(f"It's a good time to check prices in {row['category']}.")

except Exception as exc:
    st.error(f"Could not load price monitor: {exc}")
