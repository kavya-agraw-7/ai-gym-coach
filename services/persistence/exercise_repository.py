import sqlite3
import streamlit as st
from pathlib import Path

_DB_PATH = str(Path(__file__).parent.parent.parent / "data.db")

@st.cache_resource
def _get_connection():
    conn = sqlite3.connect(_DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = _get_connection()

    with conn:
        # Create users table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Create exercise table (singular name)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS exercise(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id),
                exercise_name TEXT NOT NULL,
                reps INTEGER NOT NULL DEFAULT 0,
                sets INTEGER NOT NULL DEFAULT 0,
                time INTEGER NOT NULL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )         
        """)

def get_user(username: str) -> sqlite3.Row:
    conn = _get_connection()
    return conn.execute(
        "SELECT * FROM users WHERE username = ?", (username,)
    ).fetchone()

def create_user(username: str) -> sqlite3.Row:
    conn = _get_connection()
    
    with conn:
        conn.execute(
            "INSERT INTO users (username) VALUES (?)", (username,)
        )
    return get_user(username)

def get_or_create_user(username: str) -> sqlite3.Row:
    user = get_user(username)
    if user is None:
        try:
            user = create_user(username)
        except sqlite3.IntegrityError:
            # Another session created the same user in the meantime
            user = get_user(username)
    return user

def add_exercise(user_id, exercise_name, reps, sets, time):
    conn = _get_connection()

    with conn:
        # Check if exercise already exists today - FIXED table name
        existing = conn.execute("""
            SELECT * FROM exercise 
            WHERE user_id = ? AND exercise_name = ? AND DATE(created_at) = DATE('now')
        """, (user_id, exercise_name)).fetchone()

        if existing:
            # Update existing exercise - FIXED table name
            conn.execute("""
                UPDATE exercise 
                SET reps = reps + ?, sets = sets + ?, time = time + ?
                WHERE id = ?
            """, (reps, sets, time, existing['id']))
        else:
            # Insert new exercise - FIXED table name
            conn.execute("""
                INSERT INTO exercise (user_id, exercise_name, sets, reps, time)
                VALUES (?, ?, ?, ?, ?)
            """, (user_id, exercise_name, sets, reps, time))

def get_users_exercises(user_id):
    conn = _get_connection()
    # FIXED table name from 'exercises' to 'exercise'
    return conn.execute("""
        SELECT * FROM exercise
        WHERE user_id = ?
        ORDER BY created_at DESC
    """, (user_id,)).fetchall()