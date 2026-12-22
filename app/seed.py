import json
from pathlib import Path
from app.database import get_db, init_db

ROOT = Path(__file__).parent.parent


def find_file(filename: str) -> Path:
    for p in [
        ROOT / "data" / filename,
        ROOT / "data" / "twiggy_genie_v1" / filename,
        ROOT / filename,
    ]:
        if p.exists():
            return p
    raise FileNotFoundError(f"Could not find {filename} in data/ folder")


def seed():
    init_db()
    conn = get_db()
    cur = conn.cursor()

    rest_path = find_file("restaurants.json")
    dish_path = find_file("dishes.json")

    with open(rest_path, "r", encoding="utf-8") as f:
        restaurants = json.load(f)
    with open(dish_path, "r", encoding="utf-8") as f:
        dishes = json.load(f)

    # Restaurants insert
    for r in restaurants:
        r_id = str(r.get("id") or r.get("restaurant_id"))
        cuisine = r.get("cuisine", "")
        if isinstance(cuisine, list):
            cuisine = ", ".join(cuisine)
        cur.execute(
            """
            INSERT OR REPLACE INTO restaurants
            (id, name, city, cuisine, rating, is_open, prep_time_min, distance_km, description, raw_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                r_id,
                r.get("name", ""),
                r.get("city", ""),
                cuisine,
                float(r.get("rating", 4.0) or 4.0),
                1 if r.get("is_open", True) else 0,
                int(r.get("prep_time_min") or r.get("prep_time") or 20),
                float(r.get("distance_km") or r.get("distance") or 3.0),
                r.get("description", ""),
                json.dumps(r, ensure_ascii=False),
            ),
        )

    # Dishes insert
    for d in dishes:
        d_id = str(d.get("id") or d.get("dish_id"))
        r_id = str(d.get("restaurant_id"))
        allergens = d.get("allergens", [])
        if not isinstance(allergens, list):
            allergens = [a.strip() for a in str(allergens).split(",") if a.strip()]
        is_veg = 1 if d.get("is_veg", True) else 0
        diet = d.get("diet") or ("jain" if d.get("jain_friendly") else ("veg" if is_veg else "nonveg"))

        cur.execute(
            """
            INSERT OR REPLACE INTO dishes
            (id, restaurant_id, name, category, price, is_veg, diet, spice_level, allergens, prep_time_min, raw_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                d_id,
                r_id,
                d.get("name", ""),
                d.get("category", ""),
                float(d.get("price", 0) or 0),
                is_veg,
                str(diet).lower(),
                str(d.get("spice_level", "medium")).lower(),
                json.dumps([a.lower() for a in allergens]),
                int(d.get("prep_time_min") or d.get("prep_time") or 15),
                json.dumps(d, ensure_ascii=False),
            ),
        )

    conn.commit()
    conn.close()
    print(f"Seeded {len(restaurants)} restaurants and {len(dishes)} dishes successfully!")


if __name__ == "__main__":
    seed()