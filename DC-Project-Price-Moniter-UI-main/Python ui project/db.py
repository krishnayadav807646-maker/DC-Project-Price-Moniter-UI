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
        host="gateway01.us-east-1.prod.aws.tidbcloud.com",
        user="3hcedetnfp5eGEf.root",
        password="IqLbo99x3cvURaTk",
        database="gt",
        port=4000,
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
        CREATE TABLE IF NOT EXISTS products (
        id INT AUTO_INCREMENT PRIMARY KEY,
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

def fill(conn,cur,df):
    for i in range(len(df)):
        dt_str = (f"2026-11-{1+i:02d}:{random.randint(0,23):02d}:{random.randint(0,59):02d}:{random.randint(0,59):02d}")
        sql = "insert into price_history (product_id, name, price, checked_at) values (%s, %s, %s, %s)"
        cur.execute(sql,(int(df["id"][i]),df["title"][i],float(df["price"][i]),dt_str))
    conn.commit()
    for i in range(len(df)):
        dt_str = (f"2026-12-{1+i:02d}:{random.randint(0,23):02d}:{random.randint(0,59):02d}:{random.randint(0,59):02d}")
        sql = "insert into price_history (product_id, name, price, checked_at) values (%s, %s, %s, %s)"
        low = int(round(df["price"][i] * (1 - 0.05)))
        high = int(round(df["price"][i] * (1 + 0.05)))
        cur.execute(sql, (int(df["id"][i]), df["title"][i], random.randint(low, high), dt_str))
    conn.commit()
def delete_all_data(conn,cur):
    cur.execute("delete from alerts")
    cur.execute("delete from price_history")
    cur.execute("delete from products")
    cur.execute("ALTER TABLE price_history AUTO_INCREMENT = 1")
    conn.commit()
    print("all data deleted")