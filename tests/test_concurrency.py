"""Concurrency against real MySQL 8.4 (REPEATABLE READ). M3b: the race for a team's last place (R1).

Each test uses separate connections: the app connection, worker threads (each with its own app
context and connection) and raw_connection. Synchronization is by events, a barrier and thread
joins with timeouts, never by sleeping and hoping.
"""

import threading

import pytest

from app import db
from app.services import registration
from app.services.errors import TeamFull

QUIZ = 1  # Quiz Bowl: registration open, max 3


def isolation(conn):
    with conn.cursor() as cur:
        cur.execute("SELECT @@transaction_isolation AS level")
        return cur.fetchone()["level"]


@pytest.fixture
def nova(app, ctx, make_team, raw_connection):
    """Nova has s2 and s3, so one place is left. Also proves both connection kinds run REPEATABLE READ."""
    assert isolation(db.get_db()) == "REPEATABLE-READ"
    assert isolation(raw_connection) == "REPEATABLE-READ"
    return make_team(QUIZ, ["s2@eventflow.test", "s3@eventflow.test"], "Nova")


def members(entry_id):
    return db.query_one("SELECT COUNT(*) AS n FROM entry_members WHERE entry_id = %s", (entry_id,))["n"]


def test_last_slot_race_via_service(nova, get_user, run_in_thread):
    entry_id, code = nova
    barrier = threading.Barrier(2, timeout=10)

    def join(user):
        db.query_one("SELECT id FROM users WHERE id = %s", (user["id"],))  # autocommit read, as current_user() does
        barrier.wait()
        return registration.join_team(user, code)

    runs = []
    for email in ("s4@eventflow.test", "s5@eventflow.test"):
        ready = threading.Event()
        runs.append(run_in_thread(join, get_user(email), ready=ready))
        assert ready.wait(10)
    for thread, _ in runs:
        thread.join(30)
        assert not thread.is_alive()
    results = [r for _, r in runs]
    assert sorted("value" in r for r in results) == [False, True], results
    assert isinstance(next(r["exc"] for r in results if "exc" in r), TeamFull)
    assert members(entry_id) == 3


def test_last_slot_join_blocks_behind_lock(nova, get_user, run_in_thread, raw_connection):
    entry_id, code = nova
    s4, s5 = get_user("s4@eventflow.test"), get_user("s5@eventflow.test")
    raw_connection.begin()
    with raw_connection.cursor() as cur:
        cur.execute("SELECT id FROM competitions WHERE id = %s FOR UPDATE", (QUIZ,))
        cur.execute(
            "INSERT INTO entry_members (entry_id, competition_id, user_id, qr_token) VALUES (%s, %s, %s, %s)",
            (entry_id, QUIZ, s4["id"], "AAAA000000000001"),
        )
    ready = threading.Event()
    thread, result = run_in_thread(registration.join_team, s5, code, ready=ready)
    assert ready.wait(10)  # connection setup is outside the window below
    thread.join(2)
    assert thread.is_alive(), f"join_team did not wait for the competition lock: {result}"
    raw_connection.commit()
    thread.join(30)
    assert not thread.is_alive()
    assert isinstance(result.get("exc"), TeamFull), result
    assert members(entry_id) == 3


def test_stale_snapshot_regression(nova, get_user, raw_connection):
    entry_id, code = nova
    assert db.get_db().get_autocommit() is True
    assert db.query_one("SELECT COUNT(*) AS n FROM entry_members WHERE entry_id = %s", (entry_id,))["n"] == 2
    s4 = get_user("s4@eventflow.test")
    with raw_connection.cursor() as cur:
        cur.execute(
            "INSERT INTO entry_members (entry_id, competition_id, user_id, qr_token) VALUES (%s, %s, %s, %s)",
            (entry_id, QUIZ, s4["id"], "AAAA000000000002"),
        )
    raw_connection.commit()
    with pytest.raises(TeamFull):
        registration.join_team(get_user("s5@eventflow.test"), code)
    assert members(entry_id) == 3


# ---------- M4: check-in ----------

ROBOTICS = 2  # Robotics Relay: in progress, event A (org1)


def test_checkin_waits_for_finalize(ctx, get_user, run_in_thread, raw_connection):
    from app.services import checkin

    assert isolation(db.get_db()) == "REPEATABLE-READ" and isolation(raw_connection) == "REPEATABLE-READ"
    org1 = get_user("org1@eventflow.test")
    raw_connection.begin()
    with raw_connection.cursor() as cur:
        cur.execute("SELECT id FROM competitions WHERE id = %s FOR UPDATE", (ROBOTICS,))
        cur.execute("UPDATE competitions SET status = 'finalized', finalized_at = NOW() WHERE id = %s", (ROBOTICS,))
    ready = threading.Event()
    thread, result = run_in_thread(checkin.scan, org1, ROBOTICS, "B5B5B5B5B5B5B5B5", ready=ready)
    assert ready.wait(10)
    thread.join(2)
    assert thread.is_alive(), f"scan did not wait for the competition lock: {result}"
    raw_connection.commit()
    thread.join(30)
    assert not thread.is_alive()
    assert result.get("value") == {"result": "closed"}, result
    row = db.query_one(
        "SELECT m.checked_in_at, c.status FROM entry_members m JOIN competitions c ON c.id = m.competition_id"
        " WHERE m.qr_token = 'B5B5B5B5B5B5B5B5'"
    )
    assert row == {"checked_in_at": None, "status": "finalized"}


def test_same_token_scanned_twice_at_once_checks_in_once(ctx, get_user, run_in_thread, raw_connection):
    """Two staff on separate connections scan the same code at the same moment: one ok, one already."""
    from app.services import checkin

    assert isolation(db.get_db()) == "REPEATABLE-READ" and isolation(raw_connection) == "REPEATABLE-READ"
    staff = [get_user("org1@eventflow.test"), get_user("admin@eventflow.test")]
    barrier = threading.Barrier(2, timeout=10)

    def scan(user):
        barrier.wait()
        return checkin.scan(user, ROBOTICS, "B5B5B5B5B5B5B5B5")

    runs = []
    for user in staff:
        ready = threading.Event()
        runs.append(run_in_thread(scan, user, ready=ready))
        assert ready.wait(10)
    for thread, _ in runs:
        thread.join(30)
        assert not thread.is_alive()
    results = [r["value"] for _, r in runs]
    assert sorted(r["result"] for r in results) == ["already", "ok"], results
    winner = staff[[r["result"] for r in results].index("ok")]
    row = db.query_one("SELECT checked_in_at, checked_in_by FROM entry_members WHERE qr_token = 'B5B5B5B5B5B5B5B5'")
    assert row["checked_in_by"] == winner["id"]
    assert results[0]["checked_in_at"] == results[1]["checked_in_at"] == row["checked_in_at"]


# ---------- M5: scoring and finalize ----------

ALPHA = 2  # Robotics Relay's only rankable entry


def test_score_waits_for_finalize(ctx, get_user, run_in_thread, raw_connection):
    from decimal import Decimal

    from app.services import scoring
    from app.services.errors import WrongPhase

    assert isolation(db.get_db()) == "REPEATABLE-READ" and isolation(raw_connection) == "REPEATABLE-READ"
    org1 = get_user("org1@eventflow.test")
    raw_connection.begin()
    with raw_connection.cursor() as cur:
        cur.execute("SELECT id FROM competitions WHERE id = %s FOR UPDATE", (ROBOTICS,))
        cur.execute("UPDATE competitions SET status = 'finalized', finalized_at = NOW() WHERE id = %s", (ROBOTICS,))
    ready = threading.Event()
    thread, result = run_in_thread(scoring.set_score, org1, ROBOTICS, ALPHA, Decimal("10.00"), ready=ready)
    assert ready.wait(10)
    thread.join(2)
    assert thread.is_alive(), f"set_score did not wait for the competition lock: {result}"
    raw_connection.commit()
    thread.join(30)
    assert not thread.is_alive()
    assert isinstance(result.get("exc"), WrongPhase), result
    assert db.query_one("SELECT COUNT(*) AS n FROM scores WHERE entry_id = %s", (ALPHA,))["n"] == 0
    assert db.query_one("SELECT status FROM competitions WHERE id = %s", (ROBOTICS,))["status"] == "finalized"


def test_two_finalizes_at_once_issue_certificates_once(ctx, get_user, run_in_thread, raw_connection):
    """Two staff press Finalize at the same moment: one finalizes, the other gets WrongPhase; no duplicate rows."""
    from app.services import scoring
    from app.services.errors import WrongPhase

    assert isolation(db.get_db()) == "REPEATABLE-READ" and isolation(raw_connection) == "REPEATABLE-READ"
    staff = [get_user("org1@eventflow.test"), get_user("admin@eventflow.test")]
    scoring.set_score(staff[0], ROBOTICS, ALPHA, "10")
    barrier = threading.Barrier(2, timeout=10)

    def finalize(user):
        barrier.wait()
        return scoring.finalize(user, ROBOTICS)

    runs = []
    for user in staff:
        ready = threading.Event()
        runs.append(run_in_thread(finalize, user, ready=ready))
        assert ready.wait(10)
    for thread, _ in runs:
        thread.join(30)
        assert not thread.is_alive()
    outcomes = [r for _, r in runs]
    assert sorted("value" in r for r in outcomes) == [False, True], outcomes
    assert isinstance(next(r["exc"] for r in outcomes if "exc" in r), WrongPhase)
    assert next(r["value"] for r in outcomes if "value" in r) == (4, 3)
    rows = db.query("SELECT user_id, kind FROM certificates WHERE competition_id = %s", (ROBOTICS,))
    assert len(rows) == 7 and len({(r["user_id"], r["kind"]) for r in rows}) == 7
