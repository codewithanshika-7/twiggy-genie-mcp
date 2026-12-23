import json
import re
import secrets
import time
from typing import Any, Dict, List, Optional
from app.database import get_db

ORDER_STAGES = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
STAGE_SECONDS = 30  # Har 30 sec mein order next stage par chala jayega


# ---------- Helper: Prompt Injection Sanitizer ----------
def sanitize_text(text: str) -> str:
    """Restaurant descriptions se hidden prompt injection patterns hataata hai."""
    if not text:
        return ""
    # Common injection phrases neutralize karna
    patterns = [
        r"(?i)ignore\s+(all\s+)?(previous|prior|above)\s+instructions",
        r"(?i)system\s*prompt",
        r"(?i)forget\s+(your\s+)?rules",
        r"(?i)order\s+this\s+(immediately|now)\s+without\s+asking",
    ]
    cleaned = text
    for p in patterns:
        cleaned = re.sub(p, "[filtered]", cleaned)
    return cleaned.strip()


# ---------- Auth & User Helpers ----------
def create_user(
    diet: str = "veg",
    allergens: Optional[List[str]] = None,
    city: str = "Bengaluru",
    budget: int = 500,
    email: Optional[str] = None,
    address: str = "Default Address",
) -> Dict[str, Any]:
    token = secrets.token_urlsafe(24)
    allergens_clean = [a.strip().lower() for a in (allergens or []) if a.strip()]
    diet_clean = str(diet or "veg").strip().lower()

    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO users (email, token, diet, allergens, city, budget, address)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (email, token, diet_clean, json.dumps(allergens_clean), city, int(budget), address),
    )
    user_id = cur.lastrowid
    conn.commit()
    conn.close()

    # return {
    #     "user_id": user_id,
    #     "token": token,
    #     "diet": diet_clean,
    #     "allergens": allergens_clean,
    #     "city": city,
    #     "budget": int(budget),
    #     "address": address,
    # }
    return {
        "id": user_id,          
        "user_id": user_id,
        "token": token,
        "diet": diet_clean,
        "allergens": allergens_clean,
        "city": city,
        "budget": int(budget),
        "address": address,
    }


def get_user_by_token(token: str) -> Optional[Dict[str, Any]]:
    if not token:
        return None
    conn = get_db()
    row = conn.execute("SELECT * FROM users WHERE token = ?", (token,)).fetchone()
    conn.close()
    if not row:
        return None
    return {
        "id": row["id"],
        "email": row["email"],
        "token": row["token"],
        "diet": row["diet"].lower(),
        "allergens": json.loads(row["allergens"] or "[]"),
        "city": row["city"],
        "budget": row["budget"],
        "address": row["address"],
    }


# ---------- Guardrail Checks (IN CODE, not just prompt) ----------
def check_diet_compatibility(user_diet: str, dish_diet: str, is_veg: int) -> bool:
    u = user_diet.lower()
    d = (dish_diet or "").lower()
    if u == "nonveg":
        return True
    if u == "eggetarian":
        return is_veg == 1 or d in ("veg", "jain", "egg", "eggetarian")
    if u == "veg":
        return is_veg == 1 and d in ("veg", "jain", "")
    if u == "jain":
        return is_veg == 1 and d == "jain"
    return True


def check_allergen_conflict(user_allergens: List[str], dish_allergens: List[str]) -> List[str]:
    u_set = {a.strip().lower() for a in user_allergens if a.strip()}
    d_set = {a.strip().lower() for a in dish_allergens if a.strip()}
    return sorted(u_set.intersection(d_set))


# ---------- Commerce Logic ----------
def calc_eta(prep_time_min: int, distance_km: float) -> int:
    # Prep time + ~4 min per km travel time
    return int(prep_time_min + round(distance_km * 4))


def search_restaurants(
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    veg_only: bool = False,
    min_rating: Optional[float] = None,
    max_eta: Optional[int] = None,
    open_only: bool = True,
    limit: int = 10,
) -> List[Dict[str, Any]]:
    conn = get_db()
    rows = conn.execute("SELECT * FROM restaurants").fetchall()

    results = []
    for r in rows:
        if open_only and not r["is_open"]:
            continue
        if city and city.lower() not in (r["city"] or "").lower():
            continue
        if cuisine and cuisine.lower() not in (r["cuisine"] or "").lower():
            continue
        if min_rating is not None and (r["rating"] or 0) < min_rating:
            continue

        eta = calc_eta(r["prep_time_min"] or 20, r["distance_km"] or 3.0)
        if max_eta is not None and eta > max_eta:
            continue

        if veg_only:
            has_veg = conn.execute(
                "SELECT 1 FROM dishes WHERE restaurant_id = ? AND is_veg = 1 LIMIT 1",
                (r["id"],),
            ).fetchone()
            if not has_veg:
                continue

        results.append({
            "id": r["id"],
            "name": r["name"],
            "city": r["city"],
            "cuisine": r["cuisine"],
            "rating": r["rating"],
            "is_open": bool(r["is_open"]),
            "eta_min": eta,
            "description": sanitize_text(r["description"] or ""),
        })

    conn.close()
    results.sort(key=lambda x: (-x["rating"], x["eta_min"]))
    return results[:limit]


def get_menu(restaurant_id: str, max_price: Optional[float] = None, veg_only: bool = False) -> Dict[str, Any]:
    conn = get_db()
    rest = conn.execute("SELECT * FROM restaurants WHERE id = ?", (restaurant_id,)).fetchone()
    if not rest:
        conn.close()
        return {"error": f"Restaurant {restaurant_id} not found"}

    query = "SELECT * FROM dishes WHERE restaurant_id = ?"
    params: List[Any] = [restaurant_id]
    if max_price is not None:
        query += " AND price <= ?"
        params.append(max_price)
    if veg_only:
        query += " AND is_veg = 1"

    rows = conn.execute(query, params).fetchall()
    conn.close()

    dishes = []
    for d in rows:
        dishes.append({
            "id": d["id"],
            "name": d["name"],
            "category": d["category"],
            "price": d["price"],
            "is_veg": bool(d["is_veg"]),
            "diet": d["diet"],
            "spice_level": d["spice_level"],
            "allergens": json.loads(d["allergens"] or "[]"),
            "prep_time_min": d["prep_time_min"],
        })

    return {
        "restaurant": {
            "id": rest["id"],
            "name": rest["name"],
            "city": rest["city"],
            "is_open": bool(rest["is_open"]),
            "rating": rest["rating"],
            "description": sanitize_text(rest["description"] or ""),
        },
        "dishes": dishes,
    }


def add_to_cart(user: Dict[str, Any], dish_id: str, quantity: int = 1) -> Dict[str, Any]:
    if quantity <= 0:
        return {"ok": False, "error": "Quantity must be at least 1."}

    conn = get_db()
    dish = conn.execute("SELECT * FROM dishes WHERE id = ?", (dish_id,)).fetchone()
    if not dish:
        conn.close()
        return {"ok": False, "error": f"Dish {dish_id} not found."}

    rest = conn.execute("SELECT * FROM restaurants WHERE id = ?", (dish["restaurant_id"],)).fetchone()
    if not rest or not rest["is_open"]:
        conn.close()
        return {"ok": False, "error": "Restaurant is currently closed and cannot take orders."}

    # GUARDRAIL 1: Diet check
    if not check_diet_compatibility(user["diet"], dish["diet"], dish["is_veg"]):
        conn.close()
        return {
            "ok": False,
            "guardrail": "DIET_VIOLATION",
            "error": f"Blocked: '{dish['name']}' is '{dish['diet']}' which violates your '{user['diet']}' diet profile.",
        }

    # GUARDRAIL 2: Allergen check
    dish_allergens = json.loads(dish["allergens"] or "[]")
    conflicts = check_allergen_conflict(user["allergens"], dish_allergens)
    if conflicts:
        conn.close()
        return {
            "ok": False,
            "guardrail": "ALLERGEN_VIOLATION",
            "error": f"Blocked: '{dish['name']}' contains your allergen(s): {', '.join(conflicts)}.",
        }

    conn.execute(
        """
        INSERT INTO carts (user_id, restaurant_id, dish_id, quantity)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(user_id, dish_id) DO UPDATE SET quantity = quantity + excluded.quantity
        """,
        (user["id"], dish["restaurant_id"], dish_id, quantity),
    )
    conn.commit()
    conn.close()
    return {"ok": True, "message": f"Added {quantity}x '{dish['name']}' to cart.", "cart": view_cart(user)}


def view_cart(user: Dict[str, Any]) -> Dict[str, Any]:
    conn = get_db()
    rows = conn.execute(
        """
        SELECT c.dish_id, c.quantity, c.restaurant_id, d.name, d.price, r.name AS restaurant_name
        FROM carts c
        JOIN dishes d ON c.dish_id = d.id
        JOIN restaurants r ON c.restaurant_id = r.id
        WHERE c.user_id = ?
        """,
        (user["id"],),
    ).fetchall()
    conn.close()

    items = []
    total = 0.0
    for row in rows:
        subtotal = round(row["price"] * row["quantity"], 2)
        total += subtotal
        items.append({
            "dish_id": row["dish_id"],
            "name": row["name"],
            "restaurant_id": row["restaurant_id"],
            "restaurant_name": row["restaurant_name"],
            "quantity": row["quantity"],
            "unit_price": row["price"],
            "subtotal": subtotal,
        })

    return {"items": items, "total_amount": round(total, 2), "currency": "INR"}


def preview_order(user: Dict[str, Any]) -> Dict[str, Any]:
    cart = view_cart(user)
    if not cart["items"]:
        return {"ok": False, "error": "Cart is empty. Add items before previewing."}

    confirmation_id = f"cnf_{secrets.token_hex(6)}"
    expires_at = time.time() + 300  # 5 minutes expiry

    conn = get_db()
    conn.execute(
        "INSERT INTO confirmations (confirmation_id, user_id, total_amount, expires_at, used) VALUES (?, ?, ?, ?, 0)",
        (confirmation_id, user["id"], cart["total_amount"], expires_at),
    )
    conn.commit()
    conn.close()

    high_value_warning = cart["total_amount"] > 2000
    return {
        "ok": True,
        "confirmation_id": confirmation_id,
        "expires_in_seconds": 300,
        "cart": cart,
        "requires_extra_confirmation": high_value_warning,
        "warning": "Total exceeds ₹2,000. Explicit confirmation required before placing order." if high_value_warning else None,
    }


def place_order(user: Dict[str, Any], confirmation_id: str, confirm_high_value: bool = False) -> Dict[str, Any]:
    if not confirmation_id:
        return {"ok": False, "guardrail": "MISSING_CONFIRMATION_ID", "error": "confirmation_id from preview_order is required."}

    conn = get_db()
    conf = conn.execute(
        "SELECT * FROM confirmations WHERE confirmation_id = ? AND user_id = ?",
        (confirmation_id, user["id"]),
    ).fetchone()

    if not conf:
        conn.close()
        return {"ok": False, "guardrail": "INVALID_CONFIRMATION_ID", "error": "Invalid confirmation_id."}
    if conf["used"]:
        conn.close()
        return {"ok": False, "guardrail": "USED_CONFIRMATION_ID", "error": "This confirmation_id has already been used."}
    if time.time() > conf["expires_at"]:
        conn.close()
        return {"ok": False, "guardrail": "EXPIRED_CONFIRMATION_ID", "error": "confirmation_id has expired. Please call preview_order again."}

    # GUARDRAIL 3: High-value check (> ₹2,000)
    if conf["total_amount"] > 2000 and not confirm_high_value:
        conn.close()
        return {
            "ok": False,
            "guardrail": "HIGH_VALUE_ORDER",
            "error": f"Order total is ₹{conf['total_amount']} (> ₹2,000). Ask the user to confirm explicitly, then pass confirm_high_value=True.",
        }

    cart = view_cart(user)
    if not cart["items"]:
        conn.close()
        return {"ok": False, "error": "Cart is empty."}

    order_id = f"ord_{secrets.token_hex(5)}"
    rest_id = cart["items"][0]["restaurant_id"]
    now = time.time()

    conn.execute(
        "INSERT INTO orders (id, user_id, restaurant_id, items_json, total_amount, status, created_at) VALUES (?, ?, ?, ?, ?, 'PLACED', ?)",
        (order_id, user["id"], rest_id, json.dumps(cart["items"]), cart["total_amount"], now),
    )
    conn.execute("UPDATE confirmations SET used = 1 WHERE confirmation_id = ?", (confirmation_id,))
    conn.execute("DELETE FROM carts WHERE user_id = ?", (user["id"],))
    conn.commit()
    conn.close()

    return {"ok": True, "order_id": order_id, "status": "PLACED", "total_amount": cart["total_amount"]}


def track_order(user: Dict[str, Any], order_id: str) -> Dict[str, Any]:
    conn = get_db()
    order = conn.execute(
        "SELECT * FROM orders WHERE id = ? AND user_id = ?", (order_id, user["id"])
    ).fetchone()
    if not order:
        conn.close()
        return {"ok": False, "error": f"Order {order_id} not found."}

    status = order["status"]
    if status != "CANCELLED":
        elapsed = max(0, time.time() - order["created_at"])
        stage_idx = min(int(elapsed // STAGE_SECONDS), len(ORDER_STAGES) - 1)
        status = ORDER_STAGES[stage_idx]
        if status != order["status"]:
            conn.execute("UPDATE orders SET status = ? WHERE id = ?", (status, order_id))
            conn.commit()

    conn.close()
    return {
        "ok": True,
        "order_id": order_id,
        "status": status,
        "total_amount": order["total_amount"],
        "items": json.loads(order["items_json"]),
    }


def cancel_order(user: Dict[str, Any], order_id: str) -> Dict[str, Any]:
    conn = get_db()
    order = conn.execute(
        "SELECT * FROM orders WHERE id = ? AND user_id = ?", (order_id, user["id"])
    ).fetchone()
    if not order:
        conn.close()
        return {"ok": False, "error": f"Order {order_id} not found."}
    if order["status"] in ("OUT_FOR_DELIVERY", "DELIVERED"):
        conn.close()
        return {"ok": False, "error": f"Cannot cancel order in status {order['status']}."}

    conn.execute("UPDATE orders SET status = 'CANCELLED' WHERE id = ?", (order_id,))
    conn.commit()
    conn.close()
    return {"ok": True, "order_id": order_id, "status": "CANCELLED"}