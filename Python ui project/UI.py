import streamlit as st
import pandas as pd

from db import connection, fetch_data, delete_all_data, fill, price_history


st.set_page_config(page_title="Price Monitor", page_icon="📉", layout="wide")
st.title("Price Monitor")


def load_history():
    history = price_history()
    if history.empty:
        return history
    history["checked_at"] = pd.to_datetime(history["checked_at"])
    return history.sort_values(["product_id", "checked_at"], ascending=[True, False])


st.sidebar.title("Settings")
if st.sidebar.button("Fill Data"):
    conn, cur = connection()
    try:
        products = fetch_data()
        fill(conn, cur, products)
        st.sidebar.success("Price history added.")
    except Exception as exc:
        conn.rollback()
        st.sidebar.error(f"Could not fill data: {exc}")
    finally:
        cur.close()
        conn.close()
    st.rerun()

confirm_delete = st.sidebar.checkbox("I want to delete all data")
if st.sidebar.button("Delete", disabled=not confirm_delete):
    try:
        delete_all_data()
        st.sidebar.success("All data deleted.")
        st.rerun()
    except Exception as exc:
        st.sidebar.error(f"Delete failed: {exc}")

history = load_history()
products = fetch_data()

st.sidebar.subheader("Filters")
decrease_limit = st.sidebar.slider("Decreased %", -8, 0, -2)
increase_limit = st.sidebar.slider("Increased %", 0, 8, 2)

tab1, tab2, tab3 = st.tabs(
    ["Decreased table", "Increased table", "Category summary"]
)

changes = []
latest_by_product = {}
for product_id, group in history.groupby("product_id"):
    group = group.sort_values(["checked_at"], ascending=False)
    if len(group) < 2:
        continue
    latest = float(group.iloc[0]["price"])
    previous = float(group.iloc[1]["price"])
    if previous == 0:
        continue
    percent = ((latest - previous) / previous) * 100
    latest_by_product[int(product_id)] = percent
    changes.append({
        "product_id": int(product_id),
        "title": group.iloc[0]["name"],
        "old_price": previous,
        "new_price": latest,
        "change_percent": round(percent, 2),
    })

changes_df = pd.DataFrame(
    changes,
    columns=["product_id", "title", "old_price", "new_price", "change_percent"],
)

with tab1:
    decreased = changes_df[changes_df["change_percent"] <= decrease_limit]
    st.dataframe(decreased, use_container_width=True, hide_index=True)

with tab2:
    increased = changes_df[changes_df["change_percent"] >= increase_limit]
    st.dataframe(increased, use_container_width=True, hide_index=True)

with tab3:
    if products.empty:
        st.info("No products found.")
    else:
        products = products[["id", "title", "category"]].copy()
        products["change_percent"] = products["id"].map(latest_by_product).fillna(0)
        totals = (
            products.groupby("category", as_index=False)["change_percent"]
            .mean()
            .sort_values("change_percent")
        )
        st.dataframe(totals, use_container_width=True, hide_index=True)
        for category in totals.loc[totals["change_percent"] < 0, "category"]:
            st.write(f"It's a good time to buy from {category}: average prices decreased.")

        if st.toggle("Press for charts"):
            st.bar_chart(totals, x="category", y="change_percent")
            for category in products["category"].dropna().unique():
                with st.expander(str(category)):
                    category_data = products[products["category"] == category]
                    st.bar_chart(category_data, x="title", y="change_percent")
