import pymysql
import pandas as pd
import random
import requests
def fetch_data():
    api_url="https://fakestoreapi.com/products"
    response=requests.get(api_url)
    data=response.json()
    df=pd.DataFrame(data)
    return clean(df)
def clean(df):
    for i in df["rating"]:
        df["rating"]=i["rate"]
    return df.drop(columns=["image", "description"])

def connection():
    conn=pymysql.connect(
        host="localhost",
        user="root",
        password="12345",
        database="gt",
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True)
    cur=conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INT PRIMARY KEY,
            title VARCHAR(255) NOT NULL,
            category VARCHAR(100)
        )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS price_history (
        id         INT AUTO_INCREMENT PRIMARY KEY,
        product_id  INT,
        name       varchar(255),
        price      DECIMAL(10,2) NOT NULL,
        checked_at DATETIME NOT NULL
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS alerts (
        id         INT AUTO_INCREMENT PRIMARY KEY,
        product_id INT NOT NULL,
        old_price  DECIMAL(10,2),
        new_price  DECIMAL(10,2),
        change_pct DECIMAL(6,2),
        created_at DATETIME NOT NULL,
        FOREIGN KEY (product_id) REFERENCES products(id)
    )
    """)
    conn.commit()
    return conn, cur

def fill(conn, cur, df):

    # Step 1: First insert products into products table
    for i in range(len(df)):
        sql = """
        INSERT INTO products (id, title, category)
        VALUES (%s, %s, %s)
        ON DUPLICATE KEY UPDATE
        title = VALUES(title),
        category = VALUES(category)
        """
        cur.execute(sql, (
            int(df["id"].iloc[i]),
            df["title"].iloc[i],
            df["category"].iloc[i]
        ))

    for i in range(len(df)):
        dt_str = f"2026-11-{1+i:02d} {random.randint(0,23):02d}:{random.randint(0,59):02d}:{random.randint(0,59):02d}"

        sql = """
        INSERT INTO price_history
        (product_id, name, price, checked_at)
        VALUES (%s, %s, %s, %s)
        """

        cur.execute(sql, (
            int(df["id"].iloc[i]),
            df["title"].iloc[i],
            float(df["price"].iloc[i]),
            dt_str
        ))

    for i in range(len(df)):
        dt_str = f"2026-12-{1+i:02d} {random.randint(0,23):02d}:{random.randint(0,59):02d}:{random.randint(0,59):02d}"

        low = int(round(df["price"].iloc[i] * 0.95))
        high = int(round(df["price"].iloc[i] * 1.05))

        cur.execute(sql, (
            int(df["id"].iloc[i]),
            df["title"].iloc[i],
            random.randint(low, high),
            dt_str
        ))

    conn.commit()
def delete_all_data(conn,cur):
    cur.execute("delete from alerts")
    cur.execute("delete from price_history")
    cur.execute("delete from products")
    cur.execute("ALTER TABLE price_history AUTO_INCREMENT = 1")
    conn.commit()
    print("all data deleted")

def check_alert(alert_percent=2):
    import pymysql
    conn=pymysql.connect(
        host="localhost",
        user="root",
        password="12345",
        database="gt",
        cursorclass=pymysql.cursors.DictCursor)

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


def category_summary():
    return run_query("""select p.category, count(distinct p.id)as products,round(avg(h.price),2)""")
    

