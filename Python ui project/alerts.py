from datetime import datetime

from db import connection


def check_alerts(alert_percent=2):
    """Create alerts when the latest price change reaches the chosen percentage."""
    threshold = abs(float(alert_percent))
    conn, cur = connection()
    messages = []

    try:
        cur.execute("SELECT product_id, title FROM products")
        products = cur.fetchall()

        for product in products:
            product_id = product["product_id"]
            title = product["title"]

            cur.execute(
                """SELECT price FROM price_history
                   WHERE product_id=%s
                   ORDER BY checked_at DESC, id DESC
                   LIMIT 2""",
                (product_id,),
            )
            rows = cur.fetchall()
            if len(rows) < 2:
                continue

            new_price = float(rows[0]["price"])
            old_price = float(rows[1]["price"])
            if old_price == 0:
                continue

            percent = ((new_price - old_price) / old_price) * 100
            if abs(percent) >= threshold:
                cur.execute(
                    """INSERT INTO alerts
                       (product_id, old_price, new_price, change_pct, created_at)
                       VALUES (%s, %s, %s, %s, %s)""",
                    (
                        product_id,
                        old_price,
                        new_price,
                        round(percent, 2),
                        datetime.now(),
                    ),
                )
                direction = "Drop" if percent < 0 else "Increase"
                messages.append(
                    f"{direction}: {title[:35]} | {old_price:.2f} -> "
                    f"{new_price:.2f} ({percent:+.1f}%)"
                )

        conn.commit()
        return messages
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()
