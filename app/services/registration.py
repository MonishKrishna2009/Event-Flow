"""Registration. Every write locks the competition first through db.competition_transaction().

Individuals and teams share entries and entry_members: an individual entry is an entry
with no team name and exactly one member.
"""

import secrets

import pymysql
from werkzeug.exceptions import NotFound

from app import db
from app.services.errors import (
    AlreadyRegistered,
    IndividualOnly,
    InvalidJoinCode,
    RegistrationClosed,
    TeamFull,
    TeamNameTaken,
    TeamRequired,
    TryAgain,
    ValidationError,
)

JOIN_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0, O, 1 or I


def new_token():
    return secrets.token_hex(8).upper()


def new_join_code():
    return "".join(secrets.choice(JOIN_CODE_ALPHABET) for _ in range(6))


# Duplicate keys each flow can hit, mapped to its rule. Any other database error is re-raised unchanged.
_REGISTER_KEYS = {"uq_members_comp_user": AlreadyRegistered, "uq_members_token": TryAgain}
_CREATE_KEYS = {**_REGISTER_KEYS, "uq_entries_team_name": TeamNameTaken, "uq_entries_join_code": TryAgain}
_JOIN_KEYS = {**_REGISTER_KEYS, "PRIMARY": AlreadyRegistered}  # PRIMARY: already in this very team


def _raise_duplicate(e, keys):
    errno, key = db.mysql_error(e)
    if errno == 1062 and key in keys:
        raise keys[key]() from e
    raise e


def _add_member(cur, entry_id, competition_id, user):
    cur.execute(
        "INSERT INTO entry_members (entry_id, competition_id, user_id, qr_token) VALUES (%s, %s, %s, %s)",
        (entry_id, competition_id, user["id"], new_token()),
    )


def register_individual(user, competition_id):
    with db.competition_transaction(competition_id, user["role"]) as (cur, comp):
        if comp["phase"] != "registration":
            raise RegistrationClosed()
        if comp["min_size"] != 1:
            raise TeamRequired()
        try:
            cur.execute("INSERT INTO entries (competition_id) VALUES (%s)", (competition_id,))
            entry_id = cur.lastrowid
            _add_member(cur, entry_id, competition_id, user)
        except pymysql.err.IntegrityError as e:
            _raise_duplicate(e, _REGISTER_KEYS)
    return entry_id


def _team_name(value):
    name = (value or "").strip()
    if not 1 <= len(name) <= 60:
        raise ValidationError("Team name must be 1–60 characters.", "team_name")
    return name


def _join_code(value):
    code = (value or "").strip().upper()
    if len(code) != 6 or any(ch not in JOIN_CODE_ALPHABET for ch in code):
        raise ValidationError(InvalidJoinCode.message, "join_code")
    return code


def create_team(user, competition_id, team_name):
    """Create a team with the caller as its first member. Returns (entry_id, join_code)."""
    name = _team_name(team_name)
    with db.competition_transaction(competition_id, user["role"]) as (cur, comp):
        if comp["phase"] != "registration":
            raise RegistrationClosed()
        if comp["max_size"] < 2:
            raise IndividualOnly()
        code = new_join_code()
        try:
            cur.execute(
                "INSERT INTO entries (competition_id, team_name, join_code) VALUES (%s, %s, %s)",
                (competition_id, name, code),
            )
            entry_id = cur.lastrowid
            _add_member(cur, entry_id, competition_id, user)
        except pymysql.err.IntegrityError as e:
            _raise_duplicate(e, _CREATE_KEYS)
    return entry_id, code


def join_team(user, join_code):
    """Join the team that owns join_code. Returns the entry id."""
    code = _join_code(join_code)
    # Autocommit read before BEGIN, only to learn which competition to lock; re-checked under the lock.
    found = db.query_one("SELECT competition_id FROM entries WHERE join_code = %s", (code,))
    if found is None:
        raise InvalidJoinCode()
    with db.competition_transaction(found["competition_id"], user["role"]) as (cur, comp):
        if comp["phase"] != "registration":
            raise RegistrationClosed()
        cur.execute("SELECT id FROM entries WHERE join_code = %s AND competition_id = %s", (code, comp["id"]))
        entry = cur.fetchone()
        if entry is None:
            raise InvalidJoinCode()
        cur.execute(
            "SELECT 1 FROM entry_members WHERE competition_id = %s AND user_id = %s", (comp["id"], user["id"])
        )
        if cur.fetchone() is not None:
            raise AlreadyRegistered()
        # Plain read; the snapshot was taken after the lock (the competition read), so it counts every committed join.
        cur.execute("SELECT COUNT(*) AS n FROM entry_members WHERE entry_id = %s", (entry["id"],))
        if cur.fetchone()["n"] >= comp["max_size"]:
            raise TeamFull()
        try:
            _add_member(cur, entry["id"], comp["id"], user)
        except pymysql.err.IntegrityError as e:
            _raise_duplicate(e, _JOIN_KEYS)
    return entry["id"]


def leave(user, entry_id):
    """Remove the caller from an entry, and the entry itself once it has no members.

    Returns (competition title, team name or None).
    """
    # Autocommit read before BEGIN, only to learn which competition to lock; re-checked under the lock.
    found = db.query_one("SELECT competition_id FROM entries WHERE id = %s", (entry_id,))
    if found is None:
        raise NotFound()
    with db.competition_transaction(found["competition_id"], user["role"]) as (cur, comp):
        cur.execute(
            "SELECT e.team_name FROM entry_members m JOIN entries e ON e.id = m.entry_id"
            " WHERE m.entry_id = %s AND m.user_id = %s",
            (entry_id, user["id"]),
        )
        mine = cur.fetchone()
        if mine is None:
            raise NotFound()  # not the caller's entry: same answer as an unknown id, whatever the phase
        if comp["phase"] != "registration":
            raise RegistrationClosed()
        cur.execute(
            "DELETE FROM entry_members WHERE entry_id = %s AND user_id = %s AND competition_id = %s",
            (entry_id, user["id"], comp["id"]),
        )
        cur.execute("SELECT COUNT(*) AS n FROM entry_members WHERE entry_id = %s", (entry_id,))
        if cur.fetchone()["n"] == 0:
            cur.execute("DELETE FROM entries WHERE id = %s", (entry_id,))
    return comp["title"], mine["team_name"]


def my_entries(user):
    """The caller's entries with their competition, event, team and own QR token. Active first, then finalized."""
    rows = db.query(
        "SELECT e.id AS entry_id, e.team_name, e.join_code, m.qr_token,"
        " c.id AS competition_id, c.title, c.venue, c.status, c.registration_closes_at, c.starts_at,"
        " c.min_size, c.max_size, ev.id AS event_id, ev.title AS event_title, NOW() AS now"
        " FROM entry_members m"
        " JOIN entries e ON e.id = m.entry_id"
        " JOIN competitions c ON c.id = e.competition_id"
        " JOIN events ev ON ev.id = c.event_id"
        " WHERE m.user_id = %s"
        " ORDER BY c.status = 'finalized', c.starts_at, c.id",
        (user["id"],),
    )
    # Team members by name, only for entries the caller belongs to; alphabetical, nobody marked as creator.
    members = db.query(
        "SELECT x.entry_id, u.id AS user_id, u.name FROM entry_members x JOIN users u ON u.id = x.user_id"
        " WHERE x.entry_id IN (SELECT entry_id FROM entry_members WHERE user_id = %s)"
        " ORDER BY u.name, u.id",
        (user["id"],),
    )
    for row in rows:
        row["phase"] = db.phase(row)
        row["members"] = [m for m in members if m["entry_id"] == row["entry_id"]]
        row["member_count"] = len(row["members"])
    return rows


def owns_token(user, token):
    return db.query_one(
        "SELECT 1 AS ok FROM entry_members WHERE qr_token = %s AND user_id = %s", (token, user["id"])
    ) is not None
