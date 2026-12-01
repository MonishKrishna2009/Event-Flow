"""One PyMySQL connection per request, and the transaction rules from the design.

Connections run in autocommit, so a read outside a transaction never holds a
snapshot or a metadata lock. Every write goes through transaction() or
competition_transaction().
"""

import re
from contextlib import contextmanager

import pymysql
from flask import current_app, g
from pymysql.cursors import DictCursor
from werkzeug.exceptions import NotFound

from app.services.errors import ConstraintViolated, TryAgain

CONSTRAINT_MESSAGES = {
    "chk_comp_size": "Maximum team size must be at least the minimum.",
    "chk_comp_dates": "End time must be after the start time.",
    "chk_comp_reg_close": "Registration must close no later than the start time.",
    "chk_event_dates": "Event end must not be before its start.",
    "chk_score_nonneg": "Score cannot be negative.",
    "uq_users_email": "An account with that email already exists.",
}

_DUP_KEY = re.compile(r"for key '([^']+)'")
_CHECK = re.compile(r"Check constraint '([^']+)' is violated")


def connect(**extra):
    """Open a connection with the app's database settings."""
    cfg = current_app.config
    return pymysql.connect(
        host=cfg["DB_HOST"],
        port=cfg["DB_PORT"],
        user=cfg["DB_USER"],
        password=cfg["DB_PASSWORD"],
        database=cfg["DB_NAME"],
        charset="utf8mb4",
        cursorclass=DictCursor,
        **extra,
    )


def get_db():
    if "db" not in g:
        g.db = connect(autocommit=True)
    return g.db


def close_db(exc=None):
    conn = g.pop("db", None)
    if conn is not None:
        try:
            conn.close()
        except pymysql.err.Error:
            pass


def mysql_error(e):
    """Return (errno, constraint_name or None) for a PyMySQL error."""
    errno = e.args[0] if e.args else None
    msg = str(e.args[1]) if len(e.args) > 1 else ""
    name = None
    if errno == 1062:
        keys = _DUP_KEY.findall(msg)
        if keys:
            name = keys[-1].split(".")[-1]  # MySQL 8 prefixes the table name
    elif errno == 3819:
        m = _CHECK.search(msg)
        name = m.group(1) if m else None
    return errno, name


def _map_error(e):
    """Map a database error to a ServiceError, or return None to re-raise unchanged."""
    if not isinstance(e, pymysql.err.MySQLError):
        return None
    errno, name = mysql_error(e)
    if errno in (1213, 1205):
        return TryAgain()
    if errno == 3819:
        return ConstraintViolated(CONSTRAINT_MESSAGES.get(name, ConstraintViolated.UNKNOWN_CHECK))
    if errno == 1062 and name in CONSTRAINT_MESSAGES:
        return ConstraintViolated(CONSTRAINT_MESSAGES[name])
    if errno == 1451:
        return ConstraintViolated(ConstraintViolated.IN_USE)
    return None


@contextmanager
def transaction():
    # Checked before the try, so a refused nested call never touches the outer transaction.
    if g.get("in_tx"):
        raise RuntimeError("nested transaction")
    conn = get_db()
    g.in_tx = True
    try:
        conn.begin()
        try:
            with conn.cursor() as cur:
                yield cur
            conn.commit()
        except BaseException as e:
            try:
                conn.rollback()
            except pymysql.err.Error:
                close_db(None)
            mapped = _map_error(e)
            if mapped is not None:
                raise mapped from e
            raise
    finally:
        g.in_tx = False


def phase(row):
    """Work out the competition phase from a row that includes `now`."""
    if row["status"] == "draft":
        return "draft"
    if row["status"] == "finalized":
        return "finalized"
    if row["now"] < row["registration_closes_at"]:
        return "registration"
    if row["now"] < row["starts_at"]:
        return "check_in"
    return "in_progress"


@contextmanager
def competition_transaction(competition_id, viewer_role):
    """Begin, lock the competition row, read it with NOW(), then yield (cur, row)."""
    with transaction() as cur:
        cur.execute("SELECT id FROM competitions WHERE id = %s FOR UPDATE", (competition_id,))
        if cur.fetchone() is None:
            raise NotFound()
        cur.execute(
            "SELECT c.id, c.event_id, c.title, c.status, c.registration_closes_at, c.starts_at, c.ends_at,"
            " c.min_size, c.max_size, c.higher_wins, e.status AS event_status, NOW() AS now"
            " FROM competitions c JOIN events e ON e.id = c.event_id WHERE c.id = %s",
            (competition_id,),
        )
        row = cur.fetchone()
        if viewer_role == "student" and "draft" in (row["status"], row["event_status"]):
            raise NotFound()
        row["phase"] = phase(row)
        yield cur, row


def _guard_reads():
    if g.get("in_tx"):
        raise RuntimeError("query() is not allowed inside a transaction")


def query(sql, args=None):
    _guard_reads()
    with get_db().cursor() as cur:
        cur.execute(sql, args)
        return cur.fetchall()


def query_one(sql, args=None):
    _guard_reads()
    with get_db().cursor() as cur:
        cur.execute(sql, args)
        return cur.fetchone()
