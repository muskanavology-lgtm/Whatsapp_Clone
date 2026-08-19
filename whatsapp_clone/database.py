"""
database.py
-----------
Sara SQLite database ka logic yahin hai — tables banana, users,
messages, contacts sab yahi handle hota hai. Real WhatsApp jaisa
data-model rakha gaya hai: users, messages (with status: sent /
delivered / read), and last_seen tracking.
"""

import sqlite3
import os
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

DB_PATH = os.path.join(os.path.dirname(__file__), "whatsapp.db")


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            phone TEXT UNIQUE,
            password_hash TEXT NOT NULL,
            avatar TEXT DEFAULT '',
            status_msg TEXT DEFAULT 'Hey there! I am using WhatsApp Clone',
            is_online INTEGER DEFAULT 0,
            last_seen TEXT DEFAULT ''
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sender_id INTEGER NOT NULL,
            receiver_id INTEGER NOT NULL,
            content TEXT NOT NULL,
            msg_type TEXT DEFAULT 'text',
            status TEXT DEFAULT 'sent',
            timestamp TEXT NOT NULL,
            FOREIGN KEY(sender_id) REFERENCES users(id),
            FOREIGN KEY(receiver_id) REFERENCES users(id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS contacts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            owner_id INTEGER NOT NULL,
            contact_id INTEGER NOT NULL,
            UNIQUE(owner_id, contact_id),
            FOREIGN KEY(owner_id) REFERENCES users(id),
            FOREIGN KEY(contact_id) REFERENCES users(id)
        )
    """)

    conn.commit()
    conn.close()


# ---------------- USER FUNCTIONS ----------------

def create_user(username, phone, password, avatar=""):
    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO users (username, phone, password_hash, avatar, last_seen) VALUES (?, ?, ?, ?, ?)",
            (username, phone, generate_password_hash(password), avatar, datetime.utcnow().isoformat())
        )
        conn.commit()
        user = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        return dict(user)
    except sqlite3.IntegrityError:
        return None
    finally:
        conn.close()


def verify_user(username, password):
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    conn.close()
    if user and check_password_hash(user["password_hash"], password):
        return dict(user)
    return None


def get_user_by_id(user_id):
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    return dict(user) if user else None


def get_all_users(exclude_id=None):
    conn = get_db()
    if exclude_id:
        rows = conn.execute("SELECT id, username, avatar, status_msg, is_online, last_seen FROM users WHERE id != ?", (exclude_id,)).fetchall()
    else:
        rows = conn.execute("SELECT id, username, avatar, status_msg, is_online, last_seen FROM users").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def set_online_status(user_id, is_online):
    conn = get_db()
    conn.execute(
        "UPDATE users SET is_online = ?, last_seen = ? WHERE id = ?",
        (1 if is_online else 0, datetime.utcnow().isoformat(), user_id)
    )
    conn.commit()
    conn.close()


# ---------------- MESSAGE FUNCTIONS ----------------

def save_message(sender_id, receiver_id, content, msg_type="text"):
    conn = get_db()
    ts = datetime.utcnow().isoformat()
    cur = conn.execute(
        "INSERT INTO messages (sender_id, receiver_id, content, msg_type, status, timestamp) VALUES (?, ?, ?, ?, 'sent', ?)",
        (sender_id, receiver_id, content, msg_type, ts)
    )
    conn.commit()
    msg_id = cur.lastrowid
    conn.close()
    return {
        "id": msg_id,
        "sender_id": sender_id,
        "receiver_id": receiver_id,
        "content": content,
        "msg_type": msg_type,
        "status": "sent",
        "timestamp": ts
    }


def get_conversation(user1_id, user2_id, limit=200):
    conn = get_db()
    rows = conn.execute("""
        SELECT * FROM messages
        WHERE (sender_id = ? AND receiver_id = ?) OR (sender_id = ? AND receiver_id = ?)
        ORDER BY timestamp ASC
        LIMIT ?
    """, (user1_id, user2_id, user2_id, user1_id, limit)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def mark_messages_read(sender_id, receiver_id):
    """receiver_id ne sender_id ke messages padh liye"""
    conn = get_db()
    conn.execute(
        "UPDATE messages SET status = 'read' WHERE sender_id = ? AND receiver_id = ? AND status != 'read'",
        (sender_id, receiver_id)
    )
    conn.commit()
    conn.close()


def mark_delivered(sender_id, receiver_id):
    conn = get_db()
    conn.execute(
        "UPDATE messages SET status = 'delivered' WHERE sender_id = ? AND receiver_id = ? AND status = 'sent'",
        (sender_id, receiver_id)
    )
    conn.commit()
    conn.close()


def get_last_message(user1_id, user2_id):
    conn = get_db()
    row = conn.execute("""
        SELECT * FROM messages
        WHERE (sender_id = ? AND receiver_id = ?) OR (sender_id = ? AND receiver_id = ?)
        ORDER BY timestamp DESC LIMIT 1
    """, (user1_id, user2_id, user2_id, user1_id)).fetchone()
    conn.close()
    return dict(row) if row else None


def get_unread_count(sender_id, receiver_id):
    conn = get_db()
    row = conn.execute(
        "SELECT COUNT(*) as c FROM messages WHERE sender_id = ? AND receiver_id = ? AND status != 'read'",
        (sender_id, receiver_id)
    ).fetchone()
    conn.close()
    return row["c"] if row else 0
