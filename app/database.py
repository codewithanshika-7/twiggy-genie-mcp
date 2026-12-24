import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "twiggy.db"


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db():
    conn = get_db()
    cur = conn.cursor()

    cur.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT UNIQUE,
        password_hash TEXT,
        token TEXT UNIQUE NOT NULL,
        diet TEXT NOT NULL DEFAULT 'veg',
        allergens TEXT NOT NULL DEFAULT '[]',
        city TEXT DEFAULT 'Bengaluru',
        budget INTEGER DEFAULT 500,
        address TEXT DEFAULT 'Default Address',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS restaurants (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        city TEXT,
        cuisine TEXT,
        rating REAL,
        is_open INTEGER DEFAULT 1,
        prep_time_min INTEGER DEFAULT 20,
        distance_km REAL DEFAULT 3.0,
        description TEXT,
        raw_json TEXT
    );

    CREATE TABLE IF NOT EXISTS dishes (
        id TEXT PRIMARY KEY,
        restaurant_id TEXT NOT NULL,
        name TEXT NOT NULL,
        category TEXT,
        price REAL NOT NULL,
        is_veg INTEGER DEFAULT 1,
        diet TEXT,
        spice_level TEXT,
        allergens TEXT NOT NULL DEFAULT '[]',
        prep_time_min INTEGER DEFAULT 15,
        raw_json TEXT,
        FOREIGN KEY (restaurant_id) REFERENCES restaurants(id)
    );

    CREATE TABLE IF NOT EXISTS carts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        restaurant_id TEXT NOT NULL,
        dish_id TEXT NOT NULL,
        quantity INTEGER NOT NULL DEFAULT 1 CHECK(quantity > 0),
        UNIQUE(user_id, dish_id),
        FOREIGN KEY (user_id) REFERENCES users(id),
        FOREIGN KEY (dish_id) REFERENCES dishes(id)
    );

    CREATE TABLE IF NOT EXISTS confirmations (
        confirmation_id TEXT PRIMARY KEY,
        user_id INTEGER NOT NULL,
        total_amount REAL NOT NULL,
        expires_at REAL NOT NULL,
        used INTEGER DEFAULT 0,
        cart_hash TEXT,
        FOREIGN KEY (user_id) REFERENCES users(id)
    );

    CREATE TABLE IF NOT EXISTS orders (
        id TEXT PRIMARY KEY,
        user_id INTEGER NOT NULL,
        restaurant_id TEXT NOT NULL,
        items_json TEXT NOT NULL,
        total_amount REAL NOT NULL,
        status TEXT NOT NULL DEFAULT 'PLACED'
            CHECK(status IN (
                'PLACED',
                'ACCEPTED',
                'PREPARING',
                'OUT_FOR_DELIVERY',
                'DELIVERED',
                'CANCELLED'
            )),
        created_at REAL NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users(id)
    );

    CREATE INDEX IF NOT EXISTS idx_restaurants_city
    ON restaurants(city);

    CREATE INDEX IF NOT EXISTS idx_restaurants_cuisine
    ON restaurants(cuisine);

    CREATE INDEX IF NOT EXISTS idx_restaurants_rating
    ON restaurants(rating);

    CREATE INDEX IF NOT EXISTS idx_dishes_restaurant
    ON dishes(restaurant_id);

    CREATE INDEX IF NOT EXISTS idx_carts_user
    ON carts(user_id);

    CREATE INDEX IF NOT EXISTS idx_orders_user
    ON orders(user_id);

    CREATE INDEX IF NOT EXISTS idx_confirmations_user
    ON confirmations(user_id);
    """)

    columns = [
        row["name"]
        for row in cur.execute("PRAGMA table_info(confirmations)")
    ]

    if "cart_hash" not in columns:
        cur.execute(
            "ALTER TABLE confirmations ADD COLUMN cart_hash TEXT"
        )

    conn.commit()
    conn.close()
    print(f"Database initialized at {DB_PATH}")


if __name__ == "__main__":
    init_db()