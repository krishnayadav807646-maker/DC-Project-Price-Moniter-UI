import os
from datetime import datetime, timezone

import random

import pandas as pd
import pymysql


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


# Offline demo catalogue: prices are illustrative INR values, not live retailer quotes.
# Keeping this catalogue local avoids depending on third-party APIs at deployment time.
PRODUCT_CATALOG = [
    (1, "Apple iPhone 15 128GB", "Mobiles", 54999),
    (2, "Samsung Galaxy S24 128GB", "Mobiles", 62999),
    (3, "OnePlus Nord CE4 8GB", "Mobiles", 24999),
    (4, "Redmi Note 13 Pro 5G", "Mobiles", 23999),
    (5, "Google Pixel 8a 128GB", "Mobiles", 39999),
    (6, "Apple iPad 10th Gen", "Tablets", 32900),
    (7, "Samsung Galaxy Tab S9 FE", "Tablets", 32999),
    (8, "Lenovo IdeaPad Slim 3", "Laptops", 42990),
    (9, "HP 15s Ryzen 5 Laptop", "Laptops", 48990),
    (10, "Dell Inspiron 14", "Laptops", 58990),
    (11, "Apple MacBook Air M2", "Laptops", 89990),
    (12, "ASUS TUF Gaming F15", "Laptops", 74990),
    (13, "Sony WH-1000XM5 Headphones", "Audio", 24990),
    (14, "boAt Airdopes 141", "Audio", 1299),
    (15, "Apple AirPods 3rd Gen", "Audio", 17900),
    (16, "JBL Flip 6 Speaker", "Audio", 9999),
    (17, "Samsung 55-inch 4K Smart TV", "Televisions", 45990),
    (18, "LG 43-inch 4K Smart TV", "Televisions", 32990),
    (19, "Mi 32-inch Android TV", "Televisions", 13999),
    (20, "Canon EOS 1500D Camera", "Cameras", 36990),
    (21, "Sony Alpha ZV-E10 Camera", "Cameras", 58990),
    (22, "GoPro Hero 12", "Cameras", 39990),
    (23, "Apple Watch SE", "Wearables", 24900),
    (24, "Samsung Galaxy Watch 6", "Wearables", 19999),
    (25, "Noise ColorFit Pro 5", "Wearables", 3999),
    (26, "PlayStation 5 Slim", "Gaming", 49990),
    (27, "Xbox Series S", "Gaming", 34990),
    (28, "Logitech G102 Gaming Mouse", "Gaming", 1495),
    (29, "Cosmic Byte Mechanical Keyboard", "Gaming", 2499),
    (30, "TP-Link Archer AX23 Router", "Networking", 2999),
    (31, "Samsung 1TB Portable SSD", "Storage", 8999),
    (32, "Seagate 2TB External HDD", "Storage", 6499),
    (33, "SanDisk 128GB USB Drive", "Storage", 899),
    (34, "WD 1TB NVMe SSD", "Storage", 6999),
    (35, "Boat Stone 350 Speaker", "Audio", 1499),
    (36, "Prestige 3L Pressure Cooker", "Kitchen", 1899),
    (37, "Philips Air Fryer 4.1L", "Kitchen", 6999),
    (38, "Hawkins 5L Pressure Cooker", "Kitchen", 2795),
    (39, "Pigeon Electric Kettle 1.5L", "Kitchen", 999),
    (40, "Bajaj Mixer Grinder 750W", "Kitchen", 3299),
    (41, "LG 260L Double Door Fridge", "Appliances", 28990),
    (42, "Whirlpool 7kg Washing Machine", "Appliances", 17990),
    (43, "Voltas 1.5 Ton Inverter AC", "Appliances", 36990),
    (44, "Dyson V8 Cordless Vacuum", "Appliances", 29900),
    (45, "Havells 15L Water Heater", "Appliances", 6990),
    (46, "Amul Butter 500g", "Groceries", 285),
    (47, "Fortune Sunflower Oil 1L", "Groceries", 145),
    (48, "Tata Salt 1kg", "Groceries", 28),
    (49, "Aashirvaad Atta 5kg", "Groceries", 275),
    (50, "India Gate Basmati Rice 5kg", "Groceries", 575),
    (51, "Tata Tea Gold 1kg", "Groceries", 520),
    (52, "Nescafe Classic Coffee 100g", "Groceries", 310),
    (53, "Mother Dairy Ghee 1L", "Groceries", 650),
    (54, "Kelloggs Corn Flakes 500g", "Groceries", 210),
    (55, "Dabur Honey 500g", "Groceries", 245),
    (56, "Colgate Total Toothpaste 150g", "Personal Care", 125),
    (57, "Dove Body Wash 500ml", "Personal Care", 299),
    (58, "Head and Shoulders Shampoo 650ml", "Personal Care", 399),
    (59, "Nivea Soft Cream 200ml", "Personal Care", 225),
    (60, "Dettol Handwash Refill 750ml", "Household", 165),
    (61, "Surf Excel Matic 2kg", "Household", 425),
    (62, "Vim Dishwash Gel 750ml", "Household", 165),
    (63, "Harpic Power Plus 1L", "Household", 195),
    (64, "Pampers Baby Dry Diapers M", "Baby Care", 899),
    (65, "Johnson Baby Lotion 500ml", "Baby Care", 325),
    (66, "Nike Revolution 7 Shoes", "Fashion", 3695),
    (67, "Adidas Runfalcon 3 Shoes", "Fashion", 3999),
    (68, "Puma Cotton T-shirt", "Fashion", 999),
    (69, "American Tourister Backpack", "Fashion", 1799),
    (70, "Wildcraft 55L Trekking Backpack", "Fashion", 3499),
    (71, "Milton Thermosteel Flask 1L", "Home", 899),
    (72, "Cello Plastic Storage Set", "Home", 599),
    (73, "IKEA Table Lamp", "Home", 1299),
    (74, "Philips LED Bulb 9W Pack of 2", "Home", 199),
    (75, "Amazon Basics Office Chair", "Furniture", 6999),
]


def fetch_data():
    """Return 75 local demo products with illustrative INR prices.

    Small simulated price movement makes the history/alert features testable.
    These are sample values, not live market or retailer prices.
    """
    rng = random.SystemRandom()
    rows = []
    for product_id, title, category, base_price in PRODUCT_CATALOG:
        # Initial values stay close to the catalogue price; later fetches simulate movement.
        price = round(base_price * rng.uniform(0.97, 1.03), 2)
        rows.append({
            "id": product_id,
            "title": title,
            "category": category,
            "price": price,
        })
    return pd.DataFrame(rows)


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



def add_product_price(title, category, price):
    """Create a product if needed and append a manually entered price record."""
    title = str(title).strip()[:255]
    category = str(category).strip()[:100]
    price = round(float(price), 2)
    if not title:
        raise ValueError("Product name is required.")
    if price <= 0:
        raise ValueError("Price must be greater than zero.")

    conn, cur = connection()
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    try:
        cur.execute(
            "SELECT id FROM products WHERE LOWER(title)=LOWER(%s) LIMIT 1",
            (title,),
        )
        existing = cur.fetchone()
        created = existing is None
        if created:
            cur.execute("SELECT COALESCE(MAX(id), 0) + 1 AS next_id FROM products")
            product_id = int(cur.fetchone()["next_id"])
            cur.execute(
                "INSERT INTO products (id, title, category) VALUES (%s, %s, %s)",
                (product_id, title, category),
            )
        else:
            product_id = int(existing["id"])
            cur.execute(
                "UPDATE products SET title=%s, category=%s WHERE id=%s",
                (title, category, product_id),
            )

        cur.execute(
            """INSERT INTO price_history (product_id, name, price, checked_at)
               VALUES (%s, %s, %s, %s)""",
            (product_id, title, price, now),
        )
        conn.commit()
        return product_id, created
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
