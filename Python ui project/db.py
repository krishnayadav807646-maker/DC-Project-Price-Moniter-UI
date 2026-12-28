import os
import random
from datetime import datetime, timedelta

import pandas as pd
import pymysql
import requests


API_URL = "https://fakestoreapi.com/products"


def fetch_products():
    response = requests.get(API_URL, timeout=20)
    response.raise_for_status()
    data = response.json()
    if not isinstance(data, list):
        raise ValueError("Product API returned an unexpected response.")
    return data


def clean(data):
    """Normalize Fake Store API products into a consistent DataFrame."""
    df = data.copy() if isinstance(data, pd.DataFrame) else pd.DataFrame(data)
    if df.empty:
        return pd.DataFrame(columns=["id", "title", "price", "category", "rating"])

    if "rating" in df.columns:
        df["rating"] = df["rating"].apply(
            lambda value: value.get("rate") if isinstance(value, dict) else value
        )
    for column in ("image", "description"):
        if column in df.columns:
            df = df.drop(columns=column)
    return df


def fetch_data():
    return clean(fetch_products())


def connection():
    """Connect to MySQL and create the project database/tables if needed."""
    host = os.getenv("DB_HOST", "localhost")
    user = os.getenv("DB_USER", "root")
    password = os.getenv("DB_PASSWORD", "1234")
    database = os.getenv("DB_NAME", "price_monitor")

    conn = pymysql.connect(
        host=host,
        user=user,
        password=password,
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=False,
    )
    cur = conn.cursor()
    cur.execute(f"CREATE DATABASE IF NOT EXISTS `{database}`")
    cur.execute(f"USE `{database}`")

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
            INDEX idx_price_product_date (product_id, checked_at),
            FOREIGN KEY (product_id) REFERENCES products(product_id)
                ON DELETE CASCADE
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS alerts (
            id INT AUTO_INCREMENT PRIMARY KEY,
            product_id INT NOT NULL,
            old_price DECIMAL(10,2) NOT NULL,
            new_price DECIMAL(10,2) NOT NULL,
            change_pct DECIMAL(8,2) NOT NULL,
            created_at DATETIME NOT NULL,
            FOREIGN KEY (product_id) REFERENCES products(product_id)
                ON DELETE CASCADE
        )
    """)
    conn.commit()
    return conn, cur


def setup_table():
    conn, cur = connection()
    cur.close()
    conn.close()


def store_prices(data):
    df = clean(data)
    if df.empty:
        return 0

    conn, cur = connection()
    try:
        now = datetime.now()
        for _, row in df.iterrows():
            product_id = int(row["id"])
            title = str(row["title"])
            category = str(row.get("category", "Unknown"))
            price = float(row["price"])

            cur.execute(
                """INSERT INTO products (product_id, title, category)
                   VALUES (%s, %s, %s)
                   ON DUPLICATE KEY UPDATE title=VALUES(title), category=VALUES(category)""",
                (product_id, title, category),
            )
            cur.execute(
                """INSERT INTO price_history (product_id, name, price, checked_at)
                   VALUES (%s, %s, %s, %s)""",
                (product_id, title, price, now),
            )
        conn.commit()
        return len(df)
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()


def simulates_price_changes(data):
    """Create small demo price variations while keeping the original product data."""
    df = clean(data)
    if "price" in df.columns:
        df["price"] = df["price"].apply(
            lambda value: round(max(0.01, float(value) * random.uniform(0.94, 1.06)), 2)
        )
    return df


def backfill(data, days=14):
    """Add demo history for the requested number of days."""
    df = clean(data)
    if df.empty:
        return 0

    conn, cur = connection()
    inserted = 0
    try:
        today = datetime.now()
        for _, row in df.iterrows():
            product_id = int(row["id"])
            title = str(row["title"])
            category = str(row.get("category", "Unknown"))
            current_price = float(row["price"])
            cur.execute(
                """INSERT INTO products (product_id, title, category)
                   VALUES (%s, %s, %s)
                   ON DUPLICATE KEY UPDATE title=VALUES(title), category=VALUES(category)""",
                (product_id, title, category),
            )
            for day in range(max(1, int(days)), 0, -1):
                checked_at = today - timedelta(days=day)
                demo_price = round(current_price * random.uniform(0.94, 1.06), 2)
                cur.execute(
                    """INSERT INTO price_history (product_id, name, price, checked_at)
                       VALUES (%s, %s, %s, %s)""",
                    (product_id, title, demo_price, checked_at),
                )
                inserted += 1
        conn.commit()
        return inserted
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()


def fill(conn, cur, df):
    """Compatibility helper for UI.py: store two dated snapshots per product."""
    df = clean(df)
    now = datetime.now()
    for _, row in df.iterrows():
        product_id = int(row["id"])
        title = str(row["title"])
        category = str(row.get("category", "Unknown"))
        price = float(row["price"])
        cur.execute(
            """INSERT INTO products (product_id, title, category)
               VALUES (%s, %s, %s)
               ON DUPLICATE KEY UPDATE title=VALUES(title), category=VALUES(category)""",
            (product_id, title, category),
        )
        for checked_at, amount in (
            (now - timedelta(days=1), price),
            (now, round(price * random.uniform(0.95, 1.05), 2)),
        ):
            cur.execute(
                """INSERT INTO price_history (product_id, name, price, checked_at)
                   VALUES (%s, %s, %s, %s)""",
                (product_id, title, amount, checked_at),
            )
    conn.commit()


def run_query(query, params=None):
    conn, cur = connection()
    try:
        cur.execute(query, params or ())
        if cur.description:
            return cur.fetchall()
        conn.commit()
        return cur.rowcount
    finally:
        cur.close()
        conn.close()


def price_summary():
    rows = run_query("""
        SELECT p.product_id, p.title,
               MIN(h.price) AS lowest_price, MAX(h.price) AS highest_price,
               (SELECT h2.price FROM price_history h2
                WHERE h2.product_id=p.product_id
                ORDER BY h2.checked_at DESC, h2.id DESC LIMIT 1) AS current_price
        FROM products p LEFT JOIN price_history h ON h.product_id=p.product_id
        GROUP BY p.product_id, p.title ORDER BY p.title
    """)
    return pd.DataFrame(rows)


def category_summary():
    rows = run_query("""
        SELECT p.category, COUNT(DISTINCT p.product_id) AS products,
               ROUND(AVG(latest.price), 2) AS average_price
        FROM products p
        LEFT JOIN (
            SELECT h.product_id, h.price
            FROM price_history h
            INNER JOIN (
                SELECT product_id, MAX(id) AS latest_id
                FROM price_history GROUP BY product_id
            ) x ON x.latest_id=h.id
        ) latest ON latest.product_id=p.product_id
        GROUP BY p.category ORDER BY p.category
    """)
    return pd.DataFrame(rows)


def recent_alerts(limit=100):
    return pd.DataFrame(run_query(
        """SELECT a.id, p.title, a.old_price, a.new_price,
                  a.change_pct, a.created_at
           FROM alerts a JOIN products p ON p.product_id=a.product_id
           ORDER BY a.created_at DESC LIMIT %s""",
        (int(limit),),
    ))


def price_history(product_id=None):
    if product_id is None:
        rows = run_query(
            """SELECT product_id, name, price, checked_at
               FROM price_history ORDER BY checked_at DESC, id DESC"""
        )
    else:
        rows = run_query(
            """SELECT product_id, name, price, checked_at
               FROM price_history WHERE product_id=%s
               ORDER BY checked_at DESC, id DESC""",
            (int(product_id),),
        )
    return pd.DataFrame(rows)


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
