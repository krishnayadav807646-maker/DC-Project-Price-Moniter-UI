from datetime import datetime
from db import connection

def check_alerts(aleart_percent=5):
    conn,cur=connection()
    cur.execute("select id,title from products")
    products=cur.fetchall()
    messages=[]

    for product in products:
        pid=product["id"]
        title=product["title"]

        cur.execute("select price from price_history where product_id=%s order by checked_at desc limit 2",(pid,))
        rows=cur.fetchall()

        if len(rows)<2:
            continue

        new_price=float(rows[0]["price"])
        old_price=float(rows[1]["price"])
        if old_price==0:
            continue
        percent=((new_price-old_price)/old_price)*100

        if abs(percent)>=aleart_percent:
            cur.execute("insert into alerts(product_id,old_price,new_price,change_pct,created_at) values(%s,%s,%s,%s,%s)",(pid,old_price,new_price,round(percent,2),datetime.now()))
            word="Drop" if percent<0 else "Rise"
            messages.append(f"{word}: {title[:35]} {old_price}->{new_price} ({percent:+.1f}%)")

    conn.commit()
    cur.close()
    conn.close()
    return messages