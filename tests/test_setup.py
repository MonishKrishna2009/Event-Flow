"""M0: database connection, reset, transaction rules and PyMySQL error mapping."""

import pymysql
import pytest
from flask import g

from app import db
from app.services.errors import ConstraintViolated
from tests.conftest import assert_test_db


def test_connection_works(ctx):
    assert db.query_one("SELECT 1 AS one")["one"] == 1


def test_name_guard_rejects_non_test_db():
    with pytest.raises(RuntimeError):
        assert_test_db("eventflow")
    assert_test_db("eventflow_test")


def test_check_prints_ok_three_times(app):
    result = app.test_cli_runner().invoke(args=["check"])
    assert result.exit_code == 0, result.output
    assert result.output.count("OK") == 3


def test_rollback_leaves_no_row(ctx):
    with pytest.raises(ValueError), db.transaction() as cur:
        cur.execute(
            "INSERT INTO users (email, name, password_hash, role)"
            " VALUES ('ghost@eventflow.test', 'Ghost', 'x', 'student')"
        )
        raise ValueError("boom")
    assert db.query_one("SELECT id FROM users WHERE email = 'ghost@eventflow.test'") is None


def test_nested_transaction_is_refused(ctx):
    with db.transaction():
        with pytest.raises(RuntimeError), db.transaction():
            pass
        assert g.in_tx  # the refused inner call did not clear the outer flag


def test_reset_twice_keeps_the_seed(app, ctx):
    runner = app.test_cli_runner()
    for _ in range(2):
        result = runner.invoke(args=["reset-db", "--yes"])
        assert result.exit_code == 0, result.output
    assert db.query_one("SELECT id FROM users WHERE email = 'admin@eventflow.test'") is not None


def test_connection_is_autocommit(ctx):
    assert db.get_db().get_autocommit() is True


def test_query_is_refused_inside_transaction(ctx):
    with pytest.raises(RuntimeError), db.transaction():
        db.query_one("SELECT 1")


def test_lost_connection_reports_the_original_error(ctx, raw_connection):
    conn_id = db.get_db().thread_id()
    with pytest.raises(pymysql.err.OperationalError) as info, db.transaction() as cur:
        with raw_connection.cursor() as raw:
            raw.execute("KILL %s", (conn_id,))
        cur.execute("SELECT 1")
    assert info.value.args[0] in (2006, 2013)
    assert "db" not in g


def test_mysql_error_parses_duplicate_key(ctx):
    conn = db.get_db()
    with pytest.raises(pymysql.err.IntegrityError) as info, conn.cursor() as cur:
        cur.execute(
            "INSERT INTO users (email, name, password_hash, role)"
            " VALUES ('admin@eventflow.test', 'Dup', 'x', 'admin')"
        )
    assert db.mysql_error(info.value) == (1062, "uq_users_email")


def test_check_violation_is_operational_error_and_maps(ctx):
    conn = db.get_db()
    bad_update = "UPDATE competitions SET max_size = 0 WHERE id = 1"
    with pytest.raises(pymysql.err.OperationalError) as info, conn.cursor() as cur:
        cur.execute(bad_update)
    assert db.mysql_error(info.value) == (3819, "chk_comp_size")

    with pytest.raises(ConstraintViolated) as mapped, db.transaction() as cur:
        cur.execute(bad_update)
    assert mapped.value.message == "Maximum team size must be at least the minimum."


def test_working_files_under_static_are_not_served(app, client):
    import os
    review = os.path.join(app.static_folder, "_review")
    os.makedirs(review, exist_ok=True)
    try:
        open(os.path.join(review, "probe.html"), "w").close()
        assert client.get("/static/_review/probe.html").status_code == 404
    finally:
        os.remove(os.path.join(review, "probe.html"))
        os.rmdir(review)
    for path in ("/static/src/input.css", "/static/SRC/input.css", "/static/Src/input.css", "/static/css/../src/input.css",
                 "/static/js/../src/input.css"):
        assert client.get(path).status_code == 404, path
    for path in ("/static/css/output.css", "/static/js/scan.js", "/static/vendor/html5-qrcode.min.js"):
        assert client.get(path).status_code == 200, path
