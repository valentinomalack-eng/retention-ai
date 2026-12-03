import sqlite3
import hashlib

DB_NAME = "users.db"

def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            email TEXT PRIMARY KEY,
            password_hash TEXT,
            is_pro INTEGER DEFAULT 0,
            paystack_ref TEXT
        )
    """)
    conn.commit()
    conn.close()

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def register_user(email, password):
    if not email or not password:
        return False
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    try:
        c.execute(
            "INSERT INTO users (email, password_hash) VALUES (?, ?)",
            (email.lower().strip(), hash_password(password))
        )
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()

def authenticate_user(email, password):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT password_hash, is_pro FROM users WHERE email = ?", (email.lower().strip(),))
    row = c.fetchone()
    conn.close()
    if row and row[0] == hash_password(password):
        return {"email": email.lower().strip(), "is_pro": bool(row[1])}
    return None

def upgrade_to_pro(email, reference):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute(
        "UPDATE users SET is_pro = 1, paystack_ref = ? WHERE email = ?",
        (reference, email.lower().strip())
    )
    conn.commit()
    conn.close()

def check_is_pro(email):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT is_pro FROM users WHERE email = ?", (email.lower().strip(),))
    row = c.fetchone()
    conn.close()
    return bool(row[0]) if row else False
