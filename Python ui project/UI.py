import streamlit as st
import pandas as pd
from db import connection,fetch_data,delete_all_data,fill,clean
from db import setup_table,run_query,delete_all_data
from api_client import fetch_products, clean, simulates_price_changes,store_prices,backfill
from alerts import check_alerts
from reports import price_summary, category_summary,recent_alerts,price history

conn,cur=connection()
df=fetch_data()
def filling():
    global conn,cur,df
    fill(conn,cur,df)
st.sidebar.title("Settings")
if st.sidebar.button("Fill Data"):
    filling()
    cur.execute("select * from price_history")
    row=cur.fetchall()
    df_main=pd.DataFrame(row,columns=["id","product_id","name","price","checked_at"])
    st.write(df_main)
if st.sidebar.button("Delete"):
    delete_all_data(conn,cur)

tab1,tab2=st.tabs(["Decreased table","Diffrenece from dates"])
cur.execute("select * from price_history")
row=cur.fetchall()
df_main=pd.DataFrame(row,columns=["id","product_id","name","price","checked_at"])
inc={}
dec={}
for i in range(1, 21):
    d = df_main[df_main["product_id"] == i]["price"]

    # Check karo ki 2 records available hain ya nahi
    if len(d) < 2:
        continue

    old_price = float(d.iloc[0])
    new_price = float(d.iloc[1])

    if (old_price - new_price) <= -0.05:
        inc[i] = round(((new_price - old_price) / old_price) * 100, 2)

    if (old_price - new_price) >= 0.05:
        dec[i] = round(((new_price - old_price) / old_price) * 100, 2)
rows=[]
for i,x in dec.items():
    rows.append({
    'product_id':i,
    'title':df_main.loc[i-1,"name"],
    "old_price":df_main[df_main["product_id"]==i].iloc[0]["price"],
    "new_price":df_main[df_main["product_id"]==i].iloc[1]["price"],
    "prcnt(drop)":x})
df_table = pd.DataFrame(rows,columns=['product_id', 'title', 'old_price','new_price','prcnt(drop)'])
with tab1:
    st.dataframe(df_table)

print(df_table)
cur.close()
conn.close()

