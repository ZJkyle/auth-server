"""Database setup and queries."""

import logging
from contextlib import contextmanager

import psycopg

from config import DATABASE_URL

logger = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL DEFAULT '',
    picture TEXT NOT NULL DEFAULT '',
    google_id TEXT UNIQUE,
    subscription TEXT NOT NULL DEFAULT 'free',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
CREATE INDEX IF NOT EXISTS idx_users_google_id ON users(google_id);
"""


def init_db():
    """Create tables if they don't exist."""
    with get_conn() as conn:
        conn.execute(SCHEMA)
        conn.commit()
    logger.info("Database initialized")


@contextmanager
def get_conn():
    """Get a database connection."""
    conn = psycopg.connect(DATABASE_URL)
    try:
        yield conn
    finally:
        conn.close()


def upsert_user(email: str, name: str, picture: str, google_id: str) -> dict:
    """Create or update user from OAuth login. Returns user dict."""
    with get_conn() as conn:
        row = conn.execute(
            """
            INSERT INTO users (email, name, picture, google_id)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (email) DO UPDATE SET
                name = EXCLUDED.name,
                picture = EXCLUDED.picture,
                google_id = EXCLUDED.google_id,
                updated_at = NOW()
            RETURNING id, email, name, picture, subscription, created_at
            """,
            (email, name, picture, google_id),
        ).fetchone()
        conn.commit()
        return {
            "id": row[0],
            "email": row[1],
            "name": row[2],
            "picture": row[3],
            "subscription": row[4],
            "created_at": row[5].isoformat(),
        }


def get_user_by_id(user_id: int) -> dict | None:
    """Get user by ID."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id, email, name, picture, subscription, created_at FROM users WHERE id = %s",
            (user_id,),
        ).fetchone()
        if not row:
            return None
        return {
            "id": row[0],
            "email": row[1],
            "name": row[2],
            "picture": row[3],
            "subscription": row[4],
            "created_at": row[5].isoformat(),
        }


def get_user_by_email(email: str) -> dict | None:
    """Get user by email."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id, email, name, picture, subscription, created_at FROM users WHERE email = %s",
            (email,),
        ).fetchone()
        if not row:
            return None
        return {
            "id": row[0],
            "email": row[1],
            "name": row[2],
            "picture": row[3],
            "subscription": row[4],
            "created_at": row[5].isoformat(),
        }


def update_subscription(user_id: int, subscription: str) -> bool:
    """Update user subscription status. Returns True if user found."""
    with get_conn() as conn:
        result = conn.execute(
            "UPDATE users SET subscription = %s, updated_at = NOW() WHERE id = %s",
            (subscription, user_id),
        )
        conn.commit()
        return result.rowcount > 0
