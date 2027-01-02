import os
import sqlite3
from datetime import date

from werkzeug.security import generate_password_hash

DB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "expense_tracker.db",
)

CATEGORIES = (
    "Food",
    "Transport",
    "Bills",
    "Health",
    "Entertainment",
    "Shopping",
    "Other",
)


def get_db():
    """Return a new SQLite connection. The caller is responsible for closing it."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Create the tables if they do not exist. Safe to call repeatedly."""
    conn = get_db()
    try:
        with conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id            INTEGER PRIMARY KEY AUTOINCREMENT,
                    name          TEXT NOT NULL,
                    email         TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL,
                    created_at    TEXT DEFAULT (datetime('now'))
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS expenses (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id     INTEGER NOT NULL REFERENCES users(id),
                    amount      REAL NOT NULL,
                    category    TEXT NOT NULL,
                    date        TEXT NOT NULL,
                    description TEXT,
                    created_at  TEXT DEFAULT (datetime('now'))
                )
                """
            )
    finally:
        conn.close()


def create_user(name, email, password):
    """Insert a user and return its id.

    Raises sqlite3.IntegrityError if the email is already registered.
    """
    conn = get_db()
    try:
        with conn:
            return conn.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                (name, email, generate_password_hash(password)),
            ).lastrowid
    finally:
        conn.close()


def get_user_by_email(email):
    """Return the user's id and password_hash, or None if there is no such email."""
    conn = get_db()
    try:
        return conn.execute(
            "SELECT id, password_hash FROM users WHERE email = ?", (email,)
        ).fetchone()
    finally:
        conn.close()


def get_user_by_id(user_id):
    """Return the user's id, name, email and created_at, or None."""
    conn = get_db()
    try:
        return conn.execute(
            "SELECT id, name, email, created_at FROM users WHERE id = ?", (user_id,)
        ).fetchone()
    finally:
        conn.close()


def get_expense_summary(user_id, date_from=None, date_to=None):
    """Return the total amount (0 if none) and count of the user's expenses."""
    conn = get_db()
    try:
        return conn.execute(
            "SELECT COALESCE(SUM(amount), 0) AS total, COUNT(*) AS count "
            "FROM expenses WHERE user_id = ? "
            "AND (? IS NULL OR date >= ?) AND (? IS NULL OR date <= ?)",
            (user_id, date_from, date_from, date_to, date_to),
        ).fetchone()
    finally:
        conn.close()


def get_category_totals(user_id, date_from=None, date_to=None):
    """Return the user's total per category, largest first."""
    conn = get_db()
    try:
        return conn.execute(
            "SELECT category, SUM(amount) AS total FROM expenses WHERE user_id = ? "
            "AND (? IS NULL OR date >= ?) AND (? IS NULL OR date <= ?) "
            "GROUP BY category ORDER BY total DESC, category",
            (user_id, date_from, date_from, date_to, date_to),
        ).fetchall()
    finally:
        conn.close()


def get_recent_expenses(user_id, limit=10, date_from=None, date_to=None):
    """Return the user's newest expenses, at most `limit` of them."""
    conn = get_db()
    try:
        return conn.execute(
            "SELECT id, date, category, description, amount FROM expenses "
            "WHERE user_id = ? "
            "AND (? IS NULL OR date >= ?) AND (? IS NULL OR date <= ?) "
            "ORDER BY date DESC, id DESC LIMIT ?",
            (user_id, date_from, date_from, date_to, date_to, limit),
        ).fetchall()
    finally:
        conn.close()


def create_expense(user_id, amount, category, expense_date, description=None):
    """Insert an expense and return its id."""
    conn = get_db()
    try:
        with conn:
            return conn.execute(
                "INSERT INTO expenses (user_id, amount, category, date, description) "
                "VALUES (?, ?, ?, ?, ?)",
                (user_id, amount, category, expense_date, description),
            ).lastrowid
    finally:
        conn.close()


def seed_db():
    """Insert a demo user and sample expenses, only if there are no users yet."""
    conn = get_db()
    try:
        with conn:
            if conn.execute("SELECT 1 FROM users LIMIT 1").fetchone():
                return

            user_id = conn.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                ("Demo User", "demo@spendly.com", generate_password_hash("demo123")),
            ).lastrowid

            # (day of month, amount, category, description); days stay <= 28
            # so they are valid in every month.
            samples = (
                (1, 450.0, "Food", "Groceries"),
                (4, 120.0, "Transport", "Metro card top-up"),
                (7, 1500.0, "Bills", "Electricity bill"),
                (10, 600.0, "Health", "Pharmacy"),
                (14, 350.0, "Entertainment", "Movie tickets"),
                (18, 2200.0, "Shopping", "New shoes"),
                (23, 250.0, "Other", "Gift wrap and card"),
                (27, 320.0, "Food", "Dinner out"),
            )
            today = date.today()
            conn.executemany(
                "INSERT INTO expenses (user_id, amount, category, date, description) "
                "VALUES (?, ?, ?, ?, ?)",
                [
                    (user_id, amount, category, today.replace(day=day).isoformat(), text)
                    for day, amount, category, text in samples
                ],
            )
    finally:
        conn.close()
