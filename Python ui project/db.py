import os
from datetime import datetime, timedelta
import random

import pandas as pd
import pymysql
import requests


def connection():
    """Connect to MySQL, creating the configured database when needed."""
    host = os.getenv("DB_HOST", "localhost")
    user = os.getenv("DB_USER", "root")
    password = os.getenv("DB_PASSWORD", "")
    database = os.getenv("DB_NAME", "gt")

    server = pymysql.connect(
        host=host, user=user, password=password,
        charset="utf8mb4", autocommit=True
    )
    try:
        with server.cursor() as cursor:
            cursor.execute(
                f"CREATE DATABASE IF NOT EXISTS `{database}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
    finally:
        server.close()

    conn = pymysql.connect(
        host=host, user=user, password=password, database=database,
        charset="utf8mb4", cursorclass=pymysql.cursors.DictCursor,
        autocommit=False
    )
    cur = conn.cursor()
    setup_schema(cur)
    conn.commit()
    return conn, cur


def setup_schema(cur):
    cur.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INT PRIMARY KEY,
            title VARCHAR(255) NOT NULL,
            category VARCHAR(100),
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                ON UPDATE CURRENT_TIMESTAMP
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS price_history (
            id INT AUTO_INCREMENT PRIMARY KEY,
            product_id INT NOT NULL,
            name VARCHAR(255),
            price DECIMAL(10,2) NOT NULL,
            checked_at DATETIME NOT NULL,
            INDEX idx_price_product_date (product_id, checked_at),
            CONSTRAINT fk_price_product FOREIGN KEY (product_id)
                REFERENCES products(id) ON DELETE CASCADE
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS alerts (
            id INT AUTO_INCREMENT PRIMARY KEY,
            product_id INT NOT NULL,
            old_price DECIMAL(10,2),
            new_price DECIMAL(10,2),
            change_pct DECIMAL(7,2),
            created_at DATETIME NOT NULL,
            CONSTRAINT fk_alert_product FOREIGN KEY (product_id)
                REFERENCES products(id) ON DELETE CASCADE
        )
    """)


def setup_table():
    conn, cur = connection()
    cur.close()
    conn.close()


def fetch_products():
    response = requests.get("https://fakestoreapi.com/products", timeout=20)
    response.raise_for_status()
    data = response.json()
    if not isinstance(data, list):
        raise ValueError("Product API returned an unexpected response.")
    return data


def clean(data):
    """Normalize Fake Store API product data into database-ready rows."""
    if isinstance(data, pd.DataFrame):
        records = data.to_dict("records")
    else:
        records = data

    cleaned = []
    for item in records:
        rating = item.get("rating") or {}
        cleaned.append({
            "id": int(item["id"]),
            "title": str(item.get("title", "Untitled"))[:255],
            "category": str(item.get("category", "Other"))[:100],
            "price": round(float(item.get("price", 0)), 2),
            "rating": float(rating.get("rate", 0)) if isinstance(rating, dict) else 0.0,
        })
    return pd.DataFrame(cleaned)


def simulates_price_changes(products):
    """Apply a small random movement for demo/testing purposes."""
    result = products.copy()
    if not result.empty:
        factors = [random.uniform(0.94, 1.06) for _ in range(len(result))]
        result["price"] = [
            round(float(price) * factor, 2)
            for price, factor in zip(result["price"], factors)
        ]
    return result


def store_prices(products):
    if products is None or products.empty:
        return 0

    conn, cur = connection()
    try:
        now = datetime.now()
        for row in products.to_dict("records"):
            cur.execute("""
                INSERT INTO products (id, title, category)
                VALUES (%s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    title = VALUES(title), category = VALUES(category)
            """, (int(row["id"]), row["title"], row["category"]))
            cur.execute("""
                INSERT INTO price_history (product_id, name, price, checked_at)
                VALUES (%s, %s, %s, %s)
            """, (int(row["id"]), row["title"], float(row["price"]), now))
        conn.commit()
        return len(products)
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()


def backfill(products, days=14):
    """Create clearly synthetic demo history; it is not historical market data."""
    if products is None or products.empty:
        return 0

    conn, cur = connection()
    inserted = 0
    try:
        now = datetime.now()
        for row in products.to_dict("records"):
            cur.execute("""
                INSERT INTO products (id, title, category)
                VALUES (%s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    title = VALUES(title), category = VALUES(category)
            """, (int(row["id"]), row["title"], row["category"]))
            base_price = float(row["price"])
            for day in range(days, -1, -1):
                price = round(base_price * random.uniform(0.94, 1.06), 2)
                checked_at = now - timedelta(days=day)
                cur.execute("""
                    INSERT INTO price_history (product_id, name, price, checked_at)
                    VALUES (%s, %s, %s, %s)
                """, (int(row["id"]), row["title"], price, checked_at))
                inserted += 1
        conn.commit()
        return inserted
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()


def fetch_data():
    conn, cur = connection()
    try:
        cur.execute("""
            SELECT id, product_id, name, price, checked_at
            FROM price_history ORDER BY checked_at DESC, id DESC
        """)
        return pd.DataFrame(cur.fetchall())
    finally:
        cur.close()
        conn.close()


def run_query(query, params=None):
    conn, cur = connection()
    try:
        cur.execute(query, params or ())
        rows = cur.fetchall()
        return pd.DataFrame(rows)
    finally:
        cur.close()
        conn.close()


def delete_all_data(conn=None, cur=None):
    owns_connection = conn is None or cur is None
    if owns_connection:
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
        if owns_connection:
            cur.close()
            conn.close()


def fill(conn, cur, df):
    """Compatibility helper for the original Fill Data button."""
    if df is None or df.empty:
        return
    for row in df.to_dict("records"):
        cur.execute("""
            INSERT INTO products (id, title, category)
            VALUES (%s, %s, %s)
            ON DUPLICATE KEY UPDATE
                title = VALUES(title), category = VALUES(category)
        """, (int(row["id"]), row["title"], row["category"]))
        for offset in (30, 1):
            checked_at = datetime.now() - timedelta(days=offset)
            cur.execute("""
                INSERT INTO price_history (product_id, name, price, checked_at)
                VALUES (%s, %s, %s, %s)
            """, (int(row["id"]), row["title"], float(row["price"]), checked_at))
    conn.commit()


def price_summary():
    return run_query("""
        SELECT p.id, p.title, p.category,
               ROUND(MIN(h.price), 2) AS lowest_price,
               ROUND(MAX(h.price), 2) AS highest_price,
               ROUND(AVG(h.price), 2) AS average_price,
               COUNT(h.id) AS checks
        FROM products p
        LEFT JOIN price_history h ON h.product_id = p.id
        GROUP BY p.id, p.title, p.category
        ORDER BY p.title
    """)


def category_summary():
    return run_query("""
        SELECT p.category, COUNT(DISTINCT p.id) AS products,
               ROUND(AVG(h.price), 2) AS average_price
        FROM products p
        LEFT JOIN price_history h ON h.product_id = p.id
        GROUP BY p.category
        ORDER BY p.category
    """)


def recent_alerts(limit=20):
    return run_query("""
        SELECT a.id, p.title, a.old_price, a.new_price,
               a.change_pct, a.created_at
        FROM alerts a JOIN products p ON p.id = a.product_id
        ORDER BY a.created_at DESC LIMIT %s
    """, (int(limit),))


def price_history():
    return run_query("""
        SELECT p.title, h.price, h.checked_at
        FROM price_history h JOIN products p ON p.id = h.product_id
        ORDER BY h.checked_at
    """)
