"""Scores, "did not compete", finalize and results.

Every write locks the competition first through db.competition_transaction(). Whether an entry is present,
eligible or rankable, and its rank, come only from the SQL views v_entry_total and v_ranking; nothing here
recomputes them.
"""

from decimal import Decimal, InvalidOperation

import pymysql
from werkzeug.exceptions import NotFound

from app import db
from app.services.errors import (
    FinalizeFailed,
    NotRankable,
    UnscoredEntries,
    ValidationError,
    WrongPhase,
)

SCORE_MESSAGE = "Score must be a number from 0 to 999999.99 with up to 2 decimals."
MAX_SCORE = Decimal("999999.99")

# An entry's display name: its team name, or its one member's name for an individual entry.
_NAME = (
    "COALESCE(t.team_name, (SELECT u.name FROM entry_members m JOIN users u ON u.id = m.user_id"
    " WHERE m.entry_id = t.entry_id LIMIT 1))"
)


def parse_score(value):
    """A Decimal from 0 to 999999.99 with at most 2 decimal places, or ValidationError. Never a float."""
    try:
        score = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        raise ValidationError(SCORE_MESSAGE, "score") from None
    if not score.is_finite() or score < 0 or score > MAX_SCORE or score.as_tuple().exponent < -2:
        raise ValidationError(SCORE_MESSAGE, "score")
    return score


def _entry(cur, competition_id, entry_id):
    """The entry's row from v_entry_total, read after the lock. NotFound unless it belongs to this competition."""
    cur.execute("SELECT * FROM v_entry_total WHERE entry_id = %s AND competition_id = %s", (entry_id, competition_id))
    entry = cur.fetchone()
    if entry is None:
        raise NotFound()
    return entry


def set_score(user, competition_id, entry_id, value):
    score = parse_score(value)
    with db.competition_transaction(competition_id, user["role"]) as (cur, comp):
        if comp["phase"] != "in_progress":
            raise WrongPhase()
        if not _entry(cur, competition_id, entry_id)["rankable"]:
            raise NotRankable()
        cur.execute(
            "INSERT INTO scores (entry_id, value, entered_by) VALUES (%s, %s, %s) AS new"
            " ON DUPLICATE KEY UPDATE value = new.value, entered_by = new.entered_by",
            (entry_id, score, user["id"]),
        )
    return score


def mark_did_not_compete(user, competition_id, entry_id, flag):
    if flag not in (0, 1):
        raise ValidationError("Choose whether the entry competed.", "flag")
    with db.competition_transaction(competition_id, user["role"]) as (cur, comp):
        if comp["phase"] != "in_progress":
            raise WrongPhase()
        entry = _entry(cur, competition_id, entry_id)
        if not (entry["is_present"] and entry["is_eligible"]):
            raise NotRankable()  # already unranked: the flag would mean nothing
        cur.execute(
            "UPDATE entries SET did_not_compete = %s WHERE id = %s AND competition_id = %s",
            (flag, entry_id, competition_id),
        )


def _participation(cur, competition_id):
    cur.execute(
        "INSERT INTO certificates (competition_id, user_id, entry_id, kind, verification_code)"
        " SELECT competition_id, user_id, entry_id, 'participation', UPPER(HEX(RANDOM_BYTES(6)))"
        " FROM entry_members WHERE competition_id = %s AND checked_in_at IS NOT NULL",
        (competition_id,),
    )
    return cur.rowcount


def _placement(cur, competition_id):
    cur.execute(
        "INSERT INTO certificates (competition_id, user_id, entry_id, kind, verification_code)"
        " SELECT m.competition_id, m.user_id, m.entry_id, 'placement', UPPER(HEX(RANDOM_BYTES(6)))"
        " FROM entry_members m JOIN v_ranking r ON r.entry_id = m.entry_id"
        " WHERE m.competition_id = %s AND r.competition_id = %s AND r.entry_rank <= 3 AND m.checked_in_at IS NOT NULL",
        (competition_id, competition_id),
    )
    return cur.rowcount


def finalize(user, competition_id):
    """One transaction: phase check, missing scores, every certificate row, then the status. All or nothing.

    Returns (participation certificates, placement certificates).
    """
    with db.competition_transaction(competition_id, user["role"]) as (cur, comp):
        if comp["phase"] != "in_progress":
            raise WrongPhase()  # a second finalize stops here
        cur.execute(
            f"SELECT {_NAME} AS name FROM v_entry_total t"
            " WHERE t.competition_id = %s AND t.rankable AND t.total IS NULL ORDER BY t.entry_id",
            (competition_id,),
        )
        missing = [row["name"] for row in cur.fetchall()]
        if missing:
            raise UnscoredEntries(missing)
        try:
            participation = _participation(cur, competition_id)
            placement = _placement(cur, competition_id)
        except pymysql.err.IntegrityError as e:
            raise FinalizeFailed() from e  # the unique keys are the backstop; transaction() rolls everything back
        cur.execute(
            "UPDATE competitions SET status = 'finalized', finalized_at = NOW() WHERE id = %s AND status = 'published'",
            (competition_id,),
        )
        if cur.rowcount != 1:
            raise FinalizeFailed()
    return participation, placement


# ---------- reads (autocommit; no transaction) ----------

def scoreboard(competition_id):
    """Every entry with its state from v_entry_total, its rank from v_ranking (or None) and its members."""
    return db.query(
        f"SELECT t.entry_id, t.team_name, t.total, t.member_count, t.min_size, t.is_present, t.is_eligible,"
        f" t.did_not_compete, t.rankable, r.entry_rank, {_NAME} AS name,"
        " (SELECT COUNT(*) FROM entry_members m WHERE m.entry_id = t.entry_id AND m.checked_in_at IS NOT NULL)"
        " AS present_count,"
        " (SELECT GROUP_CONCAT(u.name ORDER BY u.name SEPARATOR ', ') FROM entry_members m"
        "  JOIN users u ON u.id = m.user_id WHERE m.entry_id = t.entry_id) AS members"
        " FROM v_entry_total t LEFT JOIN v_ranking r ON r.entry_id = t.entry_id"
        " WHERE t.competition_id = %s"
        " ORDER BY t.rankable DESC, r.entry_rank IS NULL, r.entry_rank, name, t.entry_id",
        (competition_id,),
    )


def results(competition_id):
    """Ranked entries from v_ranking with their names. Ties share a rank; ties are listed by name, then entry id."""
    return db.query(
        f"SELECT t.entry_id, t.entry_rank, t.total, t.team_name, {_NAME} AS name,"
        " (SELECT GROUP_CONCAT(u.name ORDER BY u.name SEPARATOR ', ') FROM entry_members m"
        "  JOIN users u ON u.id = m.user_id WHERE m.entry_id = t.entry_id) AS members"
        " FROM v_ranking t WHERE t.competition_id = %s ORDER BY t.entry_rank, name, t.entry_id",
        (competition_id,),
    )


def finalize_preview(board):
    """What finalizing would issue now, from scoreboard rows: (ranked entries, participation, placement)."""
    ranked = [e for e in board if e["entry_rank"] is not None]
    participation = sum(e["present_count"] for e in board)
    placement = sum(e["present_count"] for e in ranked if e["entry_rank"] <= 3)
    return len(ranked), participation, placement


def my_entry(user, competition_id):
    """The viewer's own entry state in this competition (for the results page), or None."""
    return db.query_one(
        "SELECT t.entry_id, t.team_name, t.is_present, t.is_eligible, t.did_not_compete, t.total, r.entry_rank"
        " FROM entry_members m JOIN v_entry_total t ON t.entry_id = m.entry_id"
        " LEFT JOIN v_ranking r ON r.entry_id = t.entry_id"
        " WHERE m.user_id = %s AND m.competition_id = %s",
        (user["id"], competition_id),
    )
