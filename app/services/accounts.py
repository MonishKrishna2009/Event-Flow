"""Accounts: student sign-up, login checks, activation."""

from werkzeug.security import check_password_hash, generate_password_hash

from app import db
from app.services.errors import ValidationError

# Compared against when no account matches, so a wrong email costs the same scrypt time as a wrong password.
_DUMMY_HASH = generate_password_hash("not-a-real-password")


def _clean_email(email):
    email = (email or "").strip().lower()
    if email.count("@") != 1 or len(email) > 254 or email.startswith("@") or email.endswith("@"):
        raise ValidationError("Enter a valid email address.", "email")
    return email


def _clean_name(name):
    name = (name or "").strip()
    if not 1 <= len(name) <= 100:
        raise ValidationError("Name must be 1–100 characters.", "name")
    return name


def _check_password(password):
    if len(password or "") < 8:
        raise ValidationError("Password must be at least 8 characters.", "password")
    return password


def create_student(name, email, password):
    """Create a student account and return its id. A taken email raises ConstraintViolated."""
    name, email = _clean_name(name), _clean_email(email)
    password_hash = generate_password_hash(_check_password(password))
    with db.transaction() as cur:
        cur.execute(
            "INSERT INTO users (email, name, password_hash, role) VALUES (%s, %s, %s, 'student')",
            (email, name, password_hash),
        )
        return cur.lastrowid


def authenticate(email, password):
    """Return the active user row for these credentials, or None."""
    user = db.query_one(
        "SELECT id, email, name, role, is_active, password_hash FROM users WHERE email = %s",
        ((email or "").strip().lower(),),
    )
    ok = check_password_hash(user["password_hash"] if user else _DUMMY_HASH, password or "")
    if user is None or not ok or not user["is_active"]:
        return None
    del user["password_hash"]
    return user


def set_active(user_id, active):
    """Returns False when no such user exists."""
    with db.transaction() as cur:
        cur.execute("SELECT id FROM users WHERE id = %s FOR UPDATE", (user_id,))
        if cur.fetchone() is None:
            return False
        cur.execute("UPDATE users SET is_active = %s WHERE id = %s", (1 if active else 0, user_id))
    return True


def list_users():
    return db.query("SELECT id, email, name, role, is_active, created_at FROM users ORDER BY role, name")
