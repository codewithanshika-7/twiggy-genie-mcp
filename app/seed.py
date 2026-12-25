import json
from pathlib import Path

from app.database import get_db, init_db

ROOT = Path(__file__).resolve().parent.parent


def find_file(filename: str) -> Path:
    paths = [
        ROOT / "data" / filename,
        ROOT / "data" / "twiggy_genie_v1" / filename,
        ROOT / filename,
    ]

    for path in paths:
        if path.is_file():
            return path

    raise FileNotFoundError(f"Could not find {filename}")


def to_bool(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in ("true", "1", "yes")
    return bool(value)


def seed():
    init_db()

    with open(find_file("restaurants.json"), encoding="utf-8") as f:
        restaurants = json.load(f)

    with open(find_file("dishes.json"), encoding="utf-8") as f:
        dishes = json.load(f)

    conn = get_db()

    try:
        cur = conn.cursor()

        for r in restaurants:
            r_id = r.get("id") or r.get("restaurant_id")

            if not r_id:
                raise ValueError("Restaurant ID missing")

            cuisine = r.get("cuisine", "")
            if isinstance(cuisine, list):
                cuisine = ", ".join(map(str, cuisine))

            cur.execute("""
                INSERT INTO restaurants
                (id, name, city, cuisine, rating, is_open,
                 prep_time_min, distance_km, description, raw_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name=excluded.name,
                    city=excluded.city,
                    cuisine=excluded.cuisine,
                    rating=excluded.rating,
                    is_open=excluded.is_open,
                    prep_time_min=excluded.prep_time_min,
                    distance_km=excluded.distance_km,
                    description=excluded.description,
                    raw_json=excluded.raw_json
            """, (
                str(r_id),
                r.get("name", ""),
                r.get("city", ""),
                cuisine,
                float(r.get("rating") or 4.0),
                int(to_bool(r.get("is_open", True))),
                int(r.get("prep_time_min") or r.get("prep_time") or 20),
                float(r.get("distance_km") or r.get("distance") or 3.0),
                r.get("description", ""),
                json.dumps(r, ensure_ascii=False),
            ))

        for d in dishes:
            d_id = d.get("id") or d.get("dish_id")
            r_id = d.get("restaurant_id")

            if not d_id or not r_id:
                raise ValueError("Dish ID or restaurant ID missing")

            allergens = d.get("allergens") or []

            if isinstance(allergens, str):
                allergens = [
                    a.strip()
                    for a in allergens.split(",")
                    if a.strip()
                ]

            is_veg = int(
                to_bool(d.get("is_veg", False))
            )

            diet = d.get("diet") or (
                "jain" if to_bool(d.get("jain_friendly", False))
                else "veg" if is_veg else "nonveg"
            )

            cur.execute("""
                INSERT INTO dishes
                (id, restaurant_id, name, category, price,
                 is_veg, diet, spice_level, allergens,
                 prep_time_min, raw_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    restaurant_id=excluded.restaurant_id,
                    name=excluded.name,
                    category=excluded.category,
                    price=excluded.price,
                    is_veg=excluded.is_veg,
                    diet=excluded.diet,
                    spice_level=excluded.spice_level,
                    allergens=excluded.allergens,
                    prep_time_min=excluded.prep_time_min,
                    raw_json=excluded.raw_json
            """, (
                str(d_id),
                str(r_id),
                d.get("name", ""),
                d.get("category", ""),
                float(d.get("price") or 0),
                is_veg,
                str(diet).lower(),
                str(d.get("spice_level", "medium")).lower(),
                json.dumps([str(a).lower() for a in allergens]),
                int(d.get("prep_time_min") or d.get("prep_time") or 15),
                json.dumps(d, ensure_ascii=False),
            ))

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()

    print(
        f"Seeded {len(restaurants)} restaurants "
        f"and {len(dishes)} dishes successfully!"
    )


if __name__ == "__main__":
    seed()