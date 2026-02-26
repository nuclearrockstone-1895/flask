import os
import sqlite3
import hashlib

DB_PATH = os.path.join(os.path.dirname(__file__), "users.db")


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def init_db():
    if os.path.exists(DB_PATH):
        print(f"Database already exists at {DB_PATH}")
        print("Do you want to recreate it? (y/n): ", end="")
        response = input().strip().lower()
        if response != "y":
            print("Aborting...")
            return
        os.remove(DB_PATH)

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)

    users = [
        ("admin", "secret"),
        ("user", "password"),
        ("test", "test123"),
    ]

    for username, password in users:
        cursor.execute(
            "INSERT INTO users (username, password) VALUES (?, ?)",
            (username, hash_password(password))
        )
        print(f"  Created user: {username} / {password}")

    conn.commit()
    conn.close()

    print(f"\nDatabase created at {DB_PATH}")


if __name__ == "__main__":
    init_db()
