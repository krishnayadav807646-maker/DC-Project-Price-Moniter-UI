import os
import random
from datetime import datetime, timedelta

import pandas as pd
import pymysql
import requests


API_URL = "https://fakestoreapi.com/products"


def connection():
    """Connect to MySQL and create the project database if it does not exist."""
    host = os.getenv("DB_HOST", "localhost")
    user = os.getenv("DB_USER", "root")
    password = os.getenv("DB_PASSWORD", "1234")
    database = os.getenv("DB_NAME", "price_monitor")

    server = pymysql.connect(
        host=host,
        user=user,
        password=password,
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True,
    )
    try:
        with server.cursor() as cur:
            cur.execute(f"CREATE DATABASE IF NOT EXISTS `{database}`")
    finally:
        server.close()

    conn = pymysql.connect(
        host=host,
        user=user,
        password=password,
        database=database,
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=False,
    )
    cur = conn.cursor()
    setup_schema(conn, cur)
    return conn, cur


def setup_schema(conn, cur):
    cur.execute("""
        CREATE TABLE IF NOT EXISTS products (
            product_id INT PRIMARY KEY,
            title VARCHAR(255) NOT NULL,
            category VARCHAR(100)
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS price_history (
            id INT AUTO_INCREMENT PRIMARY KEY,
            product_id INT NOT NULL,
            name VARCHAR(255) NOT NULL,
            price DECIMAL(10,2) NOT NULL,
            checked_at DATETIME NOT NULL,
            INDEX idx_product_checked (product_id, checked_at),
            CONSTRAINT fk_history_product FOREIGN KEY (product_id)
                REFERENCES products(product_id) ON DELETE CASCADE
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS alerts (
            id INT AUTO_INCREMENT PRIMARY KEY,
            product_id INT NOT NULL,
            old_price DECIMAL(10,2),
            new_price DECIMAL(10,2),
            change_pct DECIMAL(8,2),
            created_at DATETIME NOT NULL,
            CONSTRAINT fk_alert_product FOREIGN KEY (product_id)
                REFERENCES products(product_id) ON DELETE CASCADE
        )
    """)
    conn.commit()


def setup_table():
    conn, cur = connection()
    cur.close()
    conn.close()


def fetch_products():
    response = requests.get(API_URL, timeout=20)
    response.raise_for_status()
    data = response.json()
    if not isinstance(data, list):
        raise ValueError("Product API returned an unexpected response.")
    return data


def clean(data):
    """Normalize FakeStore API products into a consistent DataFrame."""
    df = data.copy() if isinstance(data, pd.DataFrame) else pd.DataFrame(data)
    if df.empty:
        return pd.DataFrame(columns=["id", "title", "price", "category", "rating"])

    if "rating" in df.columns:
        df["rating"] = df["rating"].apply(
            lambda value: value.get("rate") if isinstance(value, dict) else value
        )
    else:
        df["rating"] = None

    for column in ["id", "title", "price", "category"]:
        if column not in df.columns:
            df[column] = None

    df["id"] = pd.to_numeric(df["id"], errors="coerce")
    df["price"] = pd.to_numeric(df["price"], errors="coerce")
    df = df.dropna(subset=["id", "title", "price"]).copy()
    df["id"] = df["id"].astype(int)
    return df.drop(columns=["image", "description"], errors="ignore")


def fetch_data():
    return clean(fetch_products())


def simulates_price_changes(df):
    """Apply a small random price movement for demo/testing."""
    result = df.copy()
    if not result.empty:
        result["price"] = result["price"].apply(
            lambda price: round(max(0.01, float(price) * random.uniform(0.95, 1.05)), 2)
        )
    return result


def store_prices(df):
    if df is None or df.empty:
        return 0
    conn, cur = connection()
    try:
        for _, row in df.iterrows():
            pid = int(row["id"])
            title = str(row["title"])[:255]
            cur.execute(
                """INSERT INTO products (product_id, title, category)
                   VALUES (%s, %s, %s)
                   ON DUPLICATE KEY UPDATE title=VALUES(title), category=VALUES(category)""",
                (pid, title, str(row.get("category", ""))[:100]),
            )
            cur.execute(
                """INSERT INTO price_history (product_id, name, price, checked_at)
                   VALUES (%s, %s, %s, %s)""",
                (pid, title, float(row["price"]), datetime.now()),
            )
        conn.commit()
        return len(df)
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()


def fill(conn, cur, df):
    """Save the current products and two dated price snapshots for the UI demo."""
    if df is None or df.empty:
        return
    now = datetime.now()
    for _, row in df.iterrows():
        pid = int(row["id"])
        title = str(row["title"])[:255]
        cur.execute(
            """INSERT INTO products (product_id, title, category)
               VALUES (%s, %s, %s)
               ON DUPLICATE KEY UPDATE title=VALUES(title), category=VALUES(category)""",
            (pid, title, str(row.get("category", ""))[:100]),
        )
        base_price = float(row["price"])
        for checked_at, price in [
            (now - timedelta(days=30), base_price),
            (now, round(random.uniform(0.95, 1.05) * base_price, 2)),
        ]:
            cur.execute(
                """INSERT INTO price_history (product_id, name, price, checked_at)
                   VALUES (%s, %s, %s, %s)""",
                (pid, title, price, checked_at),
            )
    conn.commit()


def backfill(df, days=14):
    """Create demo history over the requested number of days."""
    if df is None or df.empty:
        return 0
    conn, cur = connection()
    try:
        for _, row in df.iterrows():
            pid = int(row["id"])
            title = str(row["title"])[:255]
            cur.execute(
                """INSERT INTO products (product_id, title, category)
                   VALUES (%s, %s, %s)
                   ON DUPLICATE KEY UPDATE title=VALUES(title), category=VALUES(category)""",
                (pid, title, str(row.get("category", ""))[:100]),
            )
            base = float(row["price"])
            for day in range(max(1, int(days)), -1, -1):
                price = round(max(0.01, base * random.uniform(0.92, 1.08)), 2)
                cur.execute(
                    """INSERT INTO price_history (product_id, name, price, checked_at)
                       VALUES (%s, %s, %s, %s)""",
                    (pid, title, price, datetime.now() - timedelta(days=day)),
                )
        conn.commit()
        return len(df)
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()


def run_query(query, params=None):
    conn, cur = connection()
    try:
        cur.execute(query, params or ())
        rows = cur.fetchall()
        conn.commit()
        return rows
    finally:
        cur.close()
        conn.close()


def price_history(limit=500):
    return pd.DataFrame(run_query(
        """SELECT ph.product_id, p.title, p.category, ph.price, ph.checked_at
           FROM price_history ph
           JOIN products p ON p.product_id=ph.product_id
           ORDER BY ph.checked_at DESC LIMIT %s""",
        (int(limit),),
    ))


def price_summary():
    return pd.DataFrame(run_query(
        """SELECT p.product_id, p.title, p.category,
                  MIN(ph.price) AS min_price, MAX(ph.price) AS max_price,
                  (SELECT ph2.price FROM price_history ph2
                   WHERE ph2.product_id=p.product_id
                   ORDER BY ph2.checked_at DESC, ph2.id DESC LIMIT 1) AS latest_price
           FROM products p JOIN price_history ph ON ph.product_id=p.product_id
           GROUP BY p.product_id, p.title, p.category
           ORDER BY p.title"""
    ))


def category_summary():
    return pd.DataFrame(run_query(
        """SELECT p.category, COUNT(DISTINCT p.product_id) AS products,
                  ROUND(AVG(ph.price), 2) AS average_price
           FROM products p JOIN price_history ph ON ph.product_id=p.product_id
           GROUP BY p.category ORDER BY p.category"""
    ))


def recent_alerts(limit=100):
    return pd.DataFrame(run_query(
        """SELECT a.id, p.title, a.old_price, a.new_price,
                  a.change_pct, a.created_at
           FROM alerts a JOIN products p ON p.product_id=a.product_id
           ORDER BY a.created_at DESC LIMIT %s""",
        (int(limit),),
    ))


def delete_all_data(conn=None, cur=None):
    own_connection = conn is None or cur is None
    if own_connection:
        conn, cur = connection()
    try:
        cur.execute("DELETE FROM alerts")
        cur.execute("DELETE FROM price_history")
        cur.execute("DELETE FROM products")
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        if own_connection:
            cur.close()
            conn.close()
