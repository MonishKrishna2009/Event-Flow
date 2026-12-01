"""Who is logged in, and route guards for login and role."""

from functools import wraps

from flask import abort, g, jsonify, redirect, request, session

from app import db

HOME_FOR_ROLE = {"admin": "/admin/events", "organizer": "/organizer", "student": "/"}


def current_user():
    """The logged-in user's row, or None. A deactivated user is logged out here."""
    if "current_user" in g:
        return g.current_user
    user = None
    user_id = session.get("user_id")
    if user_id is not None:
        user = db.query_one("SELECT id, email, name, role, is_active FROM users WHERE id = %s", (user_id,))
        if user is None or not user["is_active"]:
            session.clear()
            user = None
    g.current_user = user
    return user


def _wants_json():
    return request.accept_mimetypes.best == "application/json"


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if current_user() is None:
            if _wants_json():
                return jsonify(error="Logged out"), 401
            return redirect("/login")
        return view(*args, **kwargs)
    return wrapped


def role_required(*roles):
    """Implies login_required; a logged-in user with another role gets 403."""
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if current_user()["role"] not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator
