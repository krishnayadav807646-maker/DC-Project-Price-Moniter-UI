import os
from datetime import datetime, timezone

import pandas as pd
import pymysql
import requests


def connection():
    """Connect to TiDB using Render environment variables."""
    required = ("TIDB_HOST", "TIDB_USER", "TIDB_PASSWORD", "TIDB_DATABASE")
    missing = [name for name in required if not os.getenv(name)]
    if missing:
        raise RuntimeError(
            "Missing database environment variables: " + ", ".join(missing)
        )

    conn = pymysql.connect(
        host=os.environ["TIDB_HOST"],
        user=os.environ["TIDB_USER"],
        password=os.environ["TIDB_PASSWORD"],
        database=os.environ["TIDB_DATABASE"],
        port=int(os.getenv("TIDB_PORT", "4000")),
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=False,
        connect_timeout=15,
        read_timeout=30,
        write_timeout=30,
        ssl={"ca": "/etc/ssl/certs/ca-certificates.crt"},
    )
    return conn, conn.cursor()


def setup_table():
    conn, cur = connection()
    try:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id INT PRIMARY KEY,
                title VARCHAR(255) NOT NULL,
                category VARCHAR(100)
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS price_history (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                product_id INT NOT NULL,
                name VARCHAR(255) NOT NULL,
                price DECIMAL(10,2) NOT NULL,
                checked_at DATETIME NOT NULL,
                INDEX idx_price_product_time (product_id, checked_at)
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS alerts (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                product_id INT NOT NULL,
                old_price DECIMAL(10,2),
                new_price DECIMAL(10,2),
                change_pct DECIMAL(7,2),
                created_at DATETIME NOT NULL,
                INDEX idx_alert_created (created_at)
            )
        """)
        conn.commit()
    finally:
        cur.close()
        conn.close()


def fetch_data():
    response = requests.get(
        "https://fakestoreapi.com/products", timeout=25
    )
    response.raise_for_status()
    return clean(pd.DataFrame(response.json()))


def clean(df):
    result = df.copy()
    if "rating" in result.columns:
        result["rating"] = result["rating"].apply(
            lambda value: value.get("rate") if isinstance(value, dict) else value
        )
    return result.drop(
        columns=["image", "description", "rating", "rating_count"],
        errors="ignore",
    )


def store_prices(df):
    if df.empty:
        return 0

    conn, cur = connection()
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    saved = 0
    try:
        for row in df.to_dict("records"):
            product_id = int(row["id"])
            title = str(row["title"])[:255]
            category = str(row.get("category", ""))[:100]
            price = float(row["price"])

            cur.execute(
                """INSERT INTO products (id, title, category)
                   VALUES (%s, %s, %s)
                   ON DUPLICATE KEY UPDATE
                   title=VALUES(title), category=VALUES(category)""",
                (product_id, title, category),
            )
            cur.execute(
                """INSERT INTO price_history
                   (product_id, name, price, checked_at)
                   VALUES (%s, %s, %s, %s)""",
                (product_id, title, price, now),
            )
            saved += 1
        conn.commit()
        return saved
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
        if query.lstrip().lower().startswith(("select", "show", "describe")):
            return cur.fetchall()
        conn.commit()
        return cur.rowcount
    finally:
        cur.close()
        conn.close()


def delete_all_data():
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
        cur.close()
        conn.close()
