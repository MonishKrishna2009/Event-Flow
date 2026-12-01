"""Shared fixtures. Every test runs against a freshly reset `*_test` database."""

import threading

import pytest

from app import create_app, db
from config import CsrfTestConfig, TestConfig

PHASE_TIMES = {
    # (registration_closes_at, starts_at, ends_at) as SQL offsets from NOW()
    "registration": ("INTERVAL 1 DAY", "INTERVAL 2 DAY", "INTERVAL 50 HOUR"),
    "check_in": ("INTERVAL -1 HOUR", "INTERVAL 1 HOUR", "INTERVAL 3 HOUR"),
    "in_progress": ("INTERVAL -2 HOUR", "INTERVAL -1 HOUR", "INTERVAL 2 HOUR"),
}


def assert_test_db(name):
    if not name or not name.endswith("_test"):
        raise RuntimeError(f"Refusing to run tests against database {name!r}: its name must end in _test.")


@pytest.fixture(scope="module")
def app():
    application = create_app(TestConfig)
    assert_test_db(application.config["DB_NAME"])
    return application


@pytest.fixture(autouse=True)
def _reset_db(app):
    assert_test_db(app.config["DB_NAME"])
    result = app.test_cli_runner().invoke(args=["reset-db", "--yes"])
    assert result.exit_code == 0, result.output + repr(result.exception)


@pytest.fixture
def ctx(app):
    with app.app_context():
        yield


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def csrf_app():
    application = create_app(CsrfTestConfig)
    assert_test_db(application.config["DB_NAME"])
    return application


@pytest.fixture
def get_user(app):
    def _get(email):
        with app.app_context():
            return db.query_one("SELECT * FROM users WHERE email = %s", (email,))
    return _get


@pytest.fixture
def login_as(client):
    def _login(email, password="demo1234"):
        return client.post("/login", data={"email": email, "password": password})
    return _login


@pytest.fixture
def raw_connection(app):
    with app.app_context():
        conn = db.connect(autocommit=False)
    with conn.cursor() as cur:
        cur.execute("SET SESSION innodb_lock_wait_timeout = 10")
    yield conn
    try:
        conn.rollback()
    finally:
        conn.close()


@pytest.fixture
def make_competition(app):
    def _make(phase, min_size=1, max_size=3, higher_wins=True, ends_at_offset=None):
        close, start, end = PHASE_TIMES[phase]
        if ends_at_offset is not None:
            end = f"INTERVAL {ends_at_offset}"  # test-only literal, e.g. "-30 MINUTE"
        with app.app_context(), db.transaction() as cur:
            cur.execute(
                "INSERT INTO competitions (event_id, title, venue, registration_closes_at, starts_at,"
                " ends_at, min_size, max_size, higher_wins, status)"
                f" VALUES (1, %s, 'Test Room', NOW() + {close}, NOW() + {start}, NOW() + {end},"
                " %s, %s, %s, 'published')",
                (f"Test {phase}", min_size, max_size, int(higher_wins)),
            )
            return cur.lastrowid
    return _make


@pytest.fixture
def make_entry(app):
    def _make(competition_id, member_emails, team_name=None, checked_in=True, score=None):
        from app.services.registration import new_join_code, new_token

        with app.app_context(), db.transaction() as cur:
            cur.execute(
                "SELECT (SELECT user_id FROM event_organizers o"
                " WHERE o.event_id = c.event_id LIMIT 1) AS organizer_id"
                " FROM competitions c WHERE c.id = %s",
                (competition_id,),
            )
            actor = cur.fetchone()["organizer_id"]
            cur.execute(
                "INSERT INTO entries (competition_id, team_name, join_code) VALUES (%s, %s, %s)",
                (competition_id, team_name, new_join_code() if team_name else None),
            )
            entry_id = cur.lastrowid
            for email in member_emails:
                cur.execute(
                    "INSERT INTO entry_members (entry_id, competition_id, user_id, qr_token,"
                    " checked_in_at, checked_in_by)"
                    " SELECT %s, %s, id, %s, IF(%s, NOW(), NULL), IF(%s, %s, NULL)"
                    " FROM users WHERE email = %s",
                    (entry_id, competition_id, new_token(), checked_in, checked_in, actor, email),
                )
            if score is not None:
                cur.execute(
                    "INSERT INTO scores (entry_id, value, entered_by) VALUES (%s, %s, %s)",
                    (entry_id, score, actor),
                )
            return entry_id
    return _make


@pytest.fixture
def make_team(app, get_user):
    def _make(competition_id, member_emails, name):
        from app.services.registration import create_team, join_team

        with app.app_context():
            entry_id, code = create_team(get_user(member_emails[0]), competition_id, name)
            for email in member_emails[1:]:
                join_team(get_user(email), code)
            return entry_id, code
    return _make


@pytest.fixture
def run_in_thread(app):
    def _run(fn, *args, ready=None):
        result = {}

        def target():
            with app.app_context():
                try:
                    conn = db.get_db()
                    with conn.cursor() as cur:
                        cur.execute("SET SESSION innodb_lock_wait_timeout = 10")
                        cur.execute("SELECT 1")
                    if ready is not None:
                        ready.set()
                    result["value"] = fn(*args)
                except BaseException as e:  # noqa: BLE001 - hand any outcome back to the test
                    result["exc"] = e

        thread = threading.Thread(target=target, daemon=True)
        thread.start()
        return thread, result
    return _run

