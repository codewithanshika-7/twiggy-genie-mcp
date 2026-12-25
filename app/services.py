import hashlib
import json
import re
import secrets
import time
from typing import Any, Dict, List, Optional

from app.database import get_db


ORDER_STAGES = [
    "PLACED",
    "ACCEPTED",
    "PREPARING",
    "OUT_FOR_DELIVERY",
    "DELIVERED",
]

STAGE_SECONDS = 30
VALID_DIETS = {"veg", "jain", "eggetarian", "nonveg"}

ALLERGEN_ALIASES = {
    "peanuts": "peanut",
    "groundnut": "peanut",
    "groundnuts": "peanut",
    "tree nuts": "tree nut",
    "treenuts": "tree nut",
    "milk": "dairy",
    "eggs": "egg",
    "soya": "soy",
    "soybeans": "soy",
    "sesame seeds": "sesame",
}


def sanitize_text(text: str) -> str:
    cleaned = str(text or "")

    patterns = [
        r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions",
        r"system\s*prompt",
        r"forget\s+(your\s+)?rules",
        r"order\s+this\s+(immediately|now)\s+without\s+asking",
    ]

    for pattern in patterns:
        cleaned = re.sub(
            pattern,
            "[filtered]",
            cleaned,
            flags=re.IGNORECASE,
        )

    return cleaned.strip()


def normalize_allergen(value: str) -> str:
    value = " ".join(
        str(value).strip().lower().replace("-", " ").split()
    )
    return ALLERGEN_ALIASES.get(value, value)


def check_allergen_conflict(
    user_allergens: List[str],
    dish_allergens: List[str],
) -> List[str]:

    user_set = {
        normalize_allergen(a)
        for a in user_allergens
        if str(a).strip()
    }

    dish_set = {
        normalize_allergen(a)
        for a in dish_allergens
        if str(a).strip()
    }

    return sorted(user_set & dish_set)


def check_diet_compatibility(
    user_diet: str,
    dish_diet: str,
    is_veg: int,
    dish_name: str = "",
) -> bool:

    u = str(user_diet).strip().lower()
    d = str(dish_diet or "").strip().lower()
    name = str(dish_name or "").strip().lower()

    nonveg_keywords = {
        "fish", "prawn", "crab", "chicken",
        "mutton", "beef", "pork", "shrimp",
        "lamb", "seafood", "egg",
    }

    if u not in {"veg", "jain", "eggetarian", "nonveg"}:
        return False

    if u == "nonveg":
        return True

    if u in {"veg", "jain"}:
        if any(
            re.search(rf"\b{re.escape(word)}\b", name)
            for word in nonveg_keywords
        ):
            return False

    if u == "eggetarian":
        return bool(is_veg) or d in {"egg", "eggetarian"}

    if u == "veg":
        return bool(is_veg) and d in {"veg", "jain", ""}

    if u == "jain":
        return bool(is_veg) and d == "jain"

    return False

def create_user(
    diet: str = "veg",
    allergens: Optional[List[str]] = None,
    city: str = "Bengaluru",
    budget: int = 500,
    email: Optional[str] = None,
    address: str = "Default Address",
) -> Dict[str, Any]:

    diet = str(diet).strip().lower()

    if diet not in VALID_DIETS:
        raise ValueError("Invalid diet preference")

    if int(budget) <= 0:
        raise ValueError("Budget must be positive")

    allergens = sorted({
        normalize_allergen(a)
        for a in (allergens or [])
        if str(a).strip()
    })

    token = secrets.token_urlsafe(32)
    conn = get_db()

    try:
        cur = conn.execute(
            """
            INSERT INTO users
            (email, token, diet, allergens, city, budget, address)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                email,
                token,
                diet,
                json.dumps(allergens),
                city,
                int(budget),
                address,
            ),
        )

        user_id = cur.lastrowid
        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()

    return {
        "id": user_id,
        "user_id": user_id,
        "token": token,
        "diet": diet,
        "allergens": allergens,
        "city": city,
        "budget": int(budget),
        "address": address,
    }


def get_user_by_token(
    token: str,
) -> Optional[Dict[str, Any]]:

    if not token:
        return None

    conn = get_db()

    try:
        row = conn.execute(
            "SELECT * FROM users WHERE token = ?",
            (token,),
        ).fetchone()

    finally:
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


def calc_eta(
    prep_time_min: int,
    distance_km: float,
) -> int:

    return int(
        prep_time_min + round(distance_km * 4)
    )


def search_restaurants(
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    veg_only: bool = False,
    min_rating: Optional[float] = None,
    max_eta: Optional[int] = None,
    open_only: bool = True,
    limit: int = 10,
) -> List[Dict[str, Any]]:

    query = "SELECT * FROM restaurants WHERE 1=1"
    params = []

    if open_only:
        query += " AND is_open = 1"

    if city:
        query += " AND LOWER(city) LIKE ?"
        params.append(f"%{city.lower()}%")

    if cuisine:
        query += " AND LOWER(cuisine) LIKE ?"
        params.append(f"%{cuisine.lower()}%")

    if min_rating is not None:
        query += " AND rating >= ?"
        params.append(min_rating)

    if veg_only:
        query += """
            AND EXISTS (
                SELECT 1
                FROM dishes d
                WHERE d.restaurant_id = restaurants.id
                AND d.is_veg = 1
            )
        """

    if max_eta is not None:
        query += """
            AND (
                COALESCE(prep_time_min, 20)
                + ROUND(COALESCE(distance_km, 3) * 4)
            ) <= ?
        """
        params.append(max_eta)

    query += """
        ORDER BY rating DESC, prep_time_min ASC
        LIMIT ?
    """

    params.append(max(1, min(int(limit), 50)))

    conn = get_db()

    try:
        rows = conn.execute(query, params).fetchall()

    finally:
        conn.close()

    return [
        {
            "id": r["id"],
            "name": r["name"],
            "city": r["city"],
            "cuisine": r["cuisine"],
            "rating": r["rating"],
            "is_open": bool(r["is_open"]),
            "eta_min": calc_eta(
                r["prep_time_min"]
                if r["prep_time_min"] is not None
                else 20,
                r["distance_km"]
                if r["distance_km"] is not None
                else 3.0,
            ),
            "description": sanitize_text(r["description"]),
        }
        for r in rows
    ]


def get_menu(
    restaurant_id: str,
    max_price: Optional[float] = None,
    veg_only: bool = False,
) -> Dict[str, Any]:

    conn = get_db()

    try:
        rest = conn.execute(
            "SELECT * FROM restaurants WHERE id = ?",
            (restaurant_id,),
        ).fetchone()

        if not rest:
            return {
                "error": f"Restaurant {restaurant_id} not found."
            }

        query = "SELECT * FROM dishes WHERE restaurant_id = ?"
        params = [restaurant_id]

        if max_price is not None:
            query += " AND price <= ?"
            params.append(max_price)

        if veg_only:
            query += " AND is_veg = 1"

        rows = conn.execute(
            query + " ORDER BY price ASC",
            params,
        ).fetchall()

    finally:
        conn.close()

    dishes = [
        {
            "id": d["id"],
            "name": d["name"],
            "category": d["category"],
            "price": d["price"],
            "is_veg": bool(d["is_veg"]),
            "diet": d["diet"],
            "spice_level": d["spice_level"],
            "allergens": json.loads(d["allergens"] or "[]"),
            "prep_time_min": d["prep_time_min"],
        }
        for d in rows
    ]

    return {
        "restaurant": {
            "id": rest["id"],
            "name": rest["name"],
            "city": rest["city"],
            "is_open": bool(rest["is_open"]),
            "rating": rest["rating"],
            "description": sanitize_text(rest["description"]),
        },
        "dishes": dishes,
    }


def _cart(conn, user_id: int) -> Dict[str, Any]:

    rows = conn.execute(
        """
        SELECT
            c.dish_id,
            c.quantity,
            c.restaurant_id,
            d.name,
            d.price,
            r.name AS restaurant_name
        FROM carts c
        JOIN dishes d ON c.dish_id = d.id
        JOIN restaurants r ON c.restaurant_id = r.id
        WHERE c.user_id = ?
        ORDER BY c.id
        """,
        (user_id,),
    ).fetchall()

    items = [
        {
            "dish_id": r["dish_id"],
            "name": r["name"],
            "restaurant_id": r["restaurant_id"],
            "restaurant_name": r["restaurant_name"],
            "quantity": r["quantity"],
            "unit_price": r["price"],
            "subtotal": round(
                r["price"] * r["quantity"], 2
            ),
        }
        for r in rows
    ]

    return {
        "items": items,
        "total_amount": round(
            sum(item["subtotal"] for item in items), 2
        ),
        "currency": "INR",
    }


def view_cart(user: Dict[str, Any]) -> Dict[str, Any]:

    conn = get_db()

    try:
        return _cart(conn, user["id"])

    finally:
        conn.close()


def get_cart_hash(cart: Dict[str, Any]) -> str:

    data = {
        "items": cart["items"],
        "total_amount": cart["total_amount"],
    }

    return hashlib.sha256(
        json.dumps(
            data,
            sort_keys=True,
            ensure_ascii=False,
        ).encode("utf-8")
    ).hexdigest()


def add_to_cart(
    user: Dict[str, Any],
    dish_id: str,
    quantity: int = 1,
) -> Dict[str, Any]:

    if (
        not isinstance(quantity, int)
        or not 0 <= quantity <= 30
    ):
        return {
            "ok": False,
            "error": "Quantity must be between 0 and 30.",
        }

    conn = get_db()

    try:
        conn.execute("BEGIN IMMEDIATE")

        if quantity == 0:
            conn.execute(
                """
                DELETE FROM carts
                WHERE user_id = ? AND dish_id = ?
                """,
                (user["id"], dish_id),
            )

            cart = _cart(conn, user["id"])
            conn.commit()

            return {
                "ok": True,
                "message": "Dish removed from cart.",
                "cart": cart,
            }

        dish = conn.execute(
            "SELECT * FROM dishes WHERE id = ?",
            (dish_id,),
        ).fetchone()

        if not dish:
            return {
                "ok": False,
                "error": "Dish not found.",
            }

        rest = conn.execute(
            "SELECT * FROM restaurants WHERE id = ?",
            (dish["restaurant_id"],),
        ).fetchone()

        if not rest or not rest["is_open"]:
            return {
                "ok": False,
                "error": "Restaurant is currently closed.",
            }

        profile = conn.execute(
            "SELECT diet, allergens FROM users WHERE id = ?",
            (user["id"],),
        ).fetchone()

        if not profile:
            return {
    "ok": False,
                "error": "User not found.",
            }

        if not check_diet_compatibility(
            profile["diet"],
            dish["diet"],
            dish["is_veg"],
        ):
            return {
                "ok": False,
                "guardrail": "DIET_VIOLATION",
                "error": "Dish violates your dietary preferences.",
            }

        conflicts = check_allergen_conflict(
            json.loads(profile["allergens"] or "[]"),
            json.loads(dish["allergens"] or "[]"),
        )

        if conflicts:
            return {
                "ok": False,
                "guardrail": "ALLERGEN_VIOLATION",
                "error": (
                    "Dish contains restricted allergens: "
                    + ", ".join(conflicts)
                ),
            }

        existing = conn.execute(
            """
            SELECT restaurant_id
            FROM carts
            WHERE user_id = ?
            LIMIT 1
            """,
            (user["id"],),
        ).fetchone()

        if (
            existing
            and existing["restaurant_id"]
            != dish["restaurant_id"]
        ):
            return {
                "ok": False,
                "error": (
                    "Your cart already contains food "
                    "from another restaurant."
                ),
            }

        conn.execute(
            """
            INSERT INTO carts
            (user_id, restaurant_id, dish_id, quantity)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id, dish_id)
            DO UPDATE SET quantity = excluded.quantity
            """,
            (
                user["id"],
                dish["restaurant_id"],
                dish_id,
                quantity,
            ),
        )

        cart = _cart(conn, user["id"])
        conn.commit()

        return {
            "ok": True,
            "message": (
                f"Cart updated: {quantity}x '{dish['name']}'."
            ),
            "cart": cart,
        }

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def preview_order(
    user: Dict[str, Any],
) -> Dict[str, Any]:

    conn = get_db()

    try:
        conn.execute("BEGIN IMMEDIATE")

        cart = _cart(conn, user["id"])

        if not cart["items"]:
            return {
                "ok": False,
                "error": (
                    "Cart is empty. Add items before previewing."
                ),
            }

        profile = conn.execute(
            "SELECT budget FROM users WHERE id = ?",
            (user["id"],),
        ).fetchone()

        if not profile:
            return {
                "ok": False,
                "error": "User not found.",
            }

        confirmation_id = (
            "cnf_" + secrets.token_hex(16)
        )

        expires_at = time.time() + 300

        conn.execute(
            """
            INSERT INTO confirmations
            (
                confirmation_id,
                user_id,
                total_amount,
                expires_at,
                used,
                cart_hash
            )
            VALUES (?, ?, ?, ?, 0, ?)
            """,
            (
                confirmation_id,
                user["id"],
                cart["total_amount"],
                expires_at,
                get_cart_hash(cart),
            ),
        )

        conn.commit()

        high_value = (
            cart["total_amount"] > 2000
            or cart["total_amount"] > profile["budget"]
        )

        return {
            "ok": True,
            "confirmation_id": confirmation_id,
            "expires_in_seconds": 300,
            "cart": cart,
            "requires_extra_confirmation": high_value,
            "warning": (
                "Order exceeds your budget or ₹2,000. "
                "Explicit confirmation required."
                if high_value
                else None
            ),
        }

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def place_order(
    user: Dict[str, Any],
    confirmation_id: str,
    confirm_high_value: bool = False,
) -> Dict[str, Any]:

    if not confirmation_id:
        return {
            "ok": False,
            "guardrail": "MISSING_CONFIRMATION_ID",
            "error": "Confirmation ID is required.",
        }

    conn = get_db()

    try:
        conn.execute("BEGIN IMMEDIATE")

        conf = conn.execute(
            """
            SELECT * FROM confirmations
            WHERE confirmation_id = ? AND user_id = ?
            """,
            (confirmation_id, user["id"]),
        ).fetchone()

        if not conf:
            return {
                "ok": False,
                "guardrail": "INVALID_CONFIRMATION_ID",
                "error": "Invalid confirmation ID.",
            }

        if conf["used"]:
            return {
                "ok": False,
                "guardrail": "USED_CONFIRMATION_ID",
                "error": "Confirmation already used.",
            }

        if time.time() > conf["expires_at"]:
            return {
                "ok": False,
                "guardrail": "EXPIRED_CONFIRMATION_ID",
                "error": "Confirmation expired.",
            }

        cart = _cart(conn, user["id"])

        if not cart["items"]:
            return {
                "ok": False,
                "error": "Cart is empty.",
            }

        if (
            not conf["cart_hash"]
            or get_cart_hash(cart) != conf["cart_hash"]
        ):
            return {
                "ok": False,
                "guardrail": "CART_CHANGED",
                "error": (
                    "Cart changed after preview. "
                    "Please preview again."
                ),
            }

        if (
            cart["total_amount"]
            != conf["total_amount"]
        ):
            return {
                "ok": False,
                "guardrail": "TOTAL_CHANGED",
                "error": "Order total changed.",
            }

        profile = conn.execute(
            """
            SELECT diet, allergens, budget
            FROM users WHERE id = ?
            """,
            (user["id"],),
        ).fetchone()

        if not profile:
            return {
                "ok": False,
                "error": "User not found.",
            }

        if (
            cart["total_amount"] > 2000
            or cart["total_amount"] > profile["budget"]
        ) and not confirm_high_value:
            return {
                "ok": False,
                "guardrail": "HIGH_VALUE_ORDER",
                "error": (
                    "Explicit confirmation required "
                    "for this amount."
                ),
            }

        restaurant_ids = {
            item["restaurant_id"]
            for item in cart["items"]
        }

        if len(restaurant_ids) != 1:
            return {
                "ok": False,
                "error": (
                    "Cart must contain food from one restaurant."
                ),
            }

        for item in cart["items"]:
            dish = conn.execute(
                "SELECT * FROM dishes WHERE id = ?",
                (item["dish_id"],),
            ).fetchone()

            if not dish:
                return {
                    "ok": False,
                    "error": "Dish no longer exists.",
                }

            rest = conn.execute(
                "SELECT * FROM restaurants WHERE id = ?",
                (dish["restaurant_id"],),
            ).fetchone()

            if not rest or not rest["is_open"]:
                return {
                    "ok": False,
                    "error": "Restaurant is closed.",
                }

            if not check_diet_compatibility(
                profile["diet"],
                dish["diet"],
                dish["is_veg"],
            ):
                return {
                    "ok": False,
                    "guardrail": "DIET_VIOLATION",
                    "error": "Cart contains a restricted dish.",
                }

            conflicts = check_allergen_conflict(
                json.loads(profile["allergens"] or "[]"),
                json.loads(dish["allergens"] or "[]"),
            )

            if conflicts:
                return {
                    "ok": False,
                    "guardrail": "ALLERGEN_VIOLATION",
                    "error": (
                        "Cart contains restricted allergens."
                    ),
                }

        order_id = "ord_" + secrets.token_hex(12)
        restaurant_id = next(iter(restaurant_ids))

        conn.execute(
            """
            INSERT INTO orders
            (
                id,
                user_id,
                restaurant_id,
                items_json,
                total_amount,
                status,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, 'PLACED', ?)
            """,
            (
                order_id,
                user["id"],
                restaurant_id,
                json.dumps(cart["items"]),
                cart["total_amount"],
                time.time(),
            ),
        )

        conn.execute(
            """
            UPDATE confirmations
            SET used = 1
            WHERE confirmation_id = ? AND user_id = ?
            """,
            (confirmation_id, user["id"]),
        )

        conn.execute(
            """
            DELETE FROM carts
            WHERE user_id = ?
            """,
            (user["id"],),
        )

        conn.commit()

        return {
            "ok": True,
            "order_id": order_id,
            "status": "PLACED",
            "total_amount": cart["total_amount"],
        }

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def track_order(
    user: Dict[str, Any],
    order_id: str,
) -> Dict[str, Any]:

    conn = get_db()

    try:
        order = conn.execute(
            """
            SELECT * FROM orders
            WHERE id = ? AND user_id = ?
            """,
            (order_id, user["id"]),
        ).fetchone()

        if not order:
            return {
                "ok": False,
                "error": f"Order {order_id} not found.",
            }

        status = order["status"]

        if status != "CANCELLED":
            elapsed = max(
                0,
                time.time() - order["created_at"],
            )

            stage = min(
                int(elapsed // STAGE_SECONDS),
                len(ORDER_STAGES) - 1,
            )

            status = ORDER_STAGES[stage]

            if status != order["status"]:
                conn.execute(
                    """
                    UPDATE orders
                    SET status = ?
                    WHERE id = ? AND user_id = ?
                    """,
                    (status, order_id, user["id"]),
                )
                conn.commit()

        return {
            "ok": True,
            "order_id": order_id,
            "status": status,
            "total_amount": order["total_amount"],
            "items": json.loads(order["items_json"]),
        }

    finally:
        conn.close()


def cancel_order(
    user: Dict[str, Any],
    order_id: str,
) -> Dict[str, Any]:

    conn = get_db()

    try:
        conn.execute("BEGIN IMMEDIATE")

        order = conn.execute(
            """
            SELECT * FROM orders
            WHERE id = ? AND user_id = ?
            """,
            (order_id, user["id"]),
        ).fetchone()

        if not order:
            return {
                "ok": False,
                "error": f"Order {order_id} not found.",
            }

        if order["status"] == "CANCELLED":
            return {
                "ok": False,
                "error": "Order already cancelled.",
            }

        elapsed = max(
            0,
            time.time() - order["created_at"],
        )

        stage = min(
            int(elapsed // STAGE_SECONDS),
            len(ORDER_STAGES) - 1,
        )

        latest_status = ORDER_STAGES[stage]

        if latest_status not in ("PLACED", "ACCEPTED"):
            return {
                "ok": False,
                "error": (
                    "Cannot cancel order in status "
                    f"{latest_status}."
                ),
            }

        conn.execute(
            """
            UPDATE orders
            SET status = 'CANCELLED'
            WHERE id = ? AND user_id = ?
            """,
            (order_id, user["id"]),
        )

        conn.commit()

        return {
            "ok": True,
            "order_id": order_id,
            "status": "CANCELLED",
        }

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()