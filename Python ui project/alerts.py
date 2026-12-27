from datetime import datetime
from db import connect
    cur=conn.cursor()
    cur.execute("select id,title from products")
    products=cur.fetchall()
    massages=[]

    for product in products_db:
        pid=product["id"]
        title=product["title"]

        cur.execute("select price from price_history where product_id=%s order by checked_at desc limit 2",(pid,))
        products_db=cur.fetchall()
        messages=[]

        for product in products_db:
            pid=product["id"]
            title=product["title"]

            cur.execute("select price from price_history where product_id=%s order by checked_at desc limit 2",(pid,))
            rows=cur.fetchall()

            if len(rows)<2:
                continue

            new_price=float(rows[0]["price"])
            old_price=float(rows[1]["price"])
            percent=((new_price-old_price)/old_price)*100

            if abs(percent)>=aleart_percent:
                cur.execute("insert into alerts(product_id,old_price,new_price,change_pct,created_at)''values(%s,%s,%s,%s,now())",(pid,old_price,new_price,round(percent,2),datetime.now()))

                word="drop" if percent<0 else "Risk"
                massages.append(f"{word}:{title[:35]}{old_price}->{new_price}({percent:+.1f}%)")

        conn.commit()
        cur.close()
        conn.close()
        return messages