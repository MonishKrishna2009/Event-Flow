"""M1: accounts, login, logout and CSRF. Role checks on M2 routes live in test_events.py."""

from app.services import accounts


def test_signup_logs_the_student_in(client):
    r = client.post("/signup", data={"name": "New Student", "email": "New@Eventflow.test", "password": "longenough"})
    assert r.status_code == 302 and r.headers["Location"] == "/"
    with client.session_transaction() as s:
        assert "user_id" in s


def test_signup_rejects_duplicate_email_with_message(client):
    r = client.post("/signup", data={"name": "Dup", "email": "s1@eventflow.test", "password": "longenough"})
    assert r.status_code == 422
    assert "An account with that email already exists." in r.get_data(as_text=True)


def test_signup_validates_inputs(client):
    r = client.post("/signup", data={"name": "X", "email": "not-an-email", "password": "longenough"})
    assert "Enter a valid email address." in r.get_data(as_text=True)
    r = client.post("/signup", data={"name": "X", "email": "x@eventflow.test", "password": "short"})
    assert "Password must be at least 8 characters." in r.get_data(as_text=True)


def test_login_and_logout(client):
    r = client.post("/login", data={"email": "s2@eventflow.test", "password": "demo1234"})
    assert r.status_code == 302
    with client.session_transaction() as s:
        assert "user_id" in s
    r = client.post("/logout")
    assert r.headers["Location"] == "/login"
    with client.session_transaction() as s:
        assert "user_id" not in s


def test_wrong_password_is_refused(client):
    r = client.post("/login", data={"email": "s2@eventflow.test", "password": "wrong-password"})
    assert r.status_code == 401
    assert "Email or password is incorrect." in r.get_data(as_text=True)


def test_login_redirects_each_role_to_its_page(app):
    # Location only: /admin/events and /organizer arrive in M2.
    for email, home in [("admin@eventflow.test", "/admin/events"),
                        ("org1@eventflow.test", "/organizer"),
                        ("s1@eventflow.test", "/")]:
        r = app.test_client().post("/login", data={"email": email, "password": "demo1234"})
        assert r.status_code == 302 and r.headers["Location"] == home, email


def test_deactivated_user_cannot_log_in(client, ctx, get_user):
    accounts.set_active(get_user("s3@eventflow.test")["id"], False)
    r = client.post("/login", data={"email": "s3@eventflow.test", "password": "demo1234"})
    assert r.status_code == 401


def test_set_active_switches_off_and_on(ctx, get_user):
    uid = get_user("s4@eventflow.test")["id"]
    accounts.set_active(uid, False)
    assert get_user("s4@eventflow.test")["is_active"] == 0
    accounts.set_active(uid, True)
    assert get_user("s4@eventflow.test")["is_active"] == 1


def test_deactivated_while_logged_in_is_logged_out(app, client, get_user):
    assert client.post("/login", data={"email": "s5@eventflow.test", "password": "demo1234"}).status_code == 302
    with client.session_transaction() as s:
        assert "user_id" in s
    with app.app_context():  # its own context, so no cached user is shared with the requests
        accounts.set_active(get_user("s5@eventflow.test")["id"], False)
    r = client.get("/login")  # any page that reads the current user
    assert r.status_code == 200
    with client.session_transaction() as s:
        assert "user_id" not in s


def test_post_without_csrf_token_gets_400(csrf_app):
    r = csrf_app.test_client().post("/login", data={"email": "s1@eventflow.test", "password": "demo1234"})
    assert r.status_code == 400


def test_password_is_stored_hashed(ctx, get_user):
    accounts.create_student("Hash Check", "hash@eventflow.test", "plain-text-pw")
    assert get_user("hash@eventflow.test")["password_hash"].startswith("scrypt:")


def _guarded_app():
    """A separate app with test-only routes, so the guards are checked before M2's real pages exist."""
    from app import create_app
    from app.auth.decorators import login_required, role_required
    from config import TestConfig

    guarded = create_app(TestConfig)
    guarded.add_url_rule("/t/any", "t_any", login_required(lambda: "ok"))
    guarded.add_url_rule("/t/staff", "t_staff", role_required("organizer", "admin")(lambda: "ok"))
    return guarded


def test_guards_enforce_login_and_role():
    c = _guarded_app().test_client()
    assert c.get("/t/any").headers["Location"] == "/login"
    r = c.get("/t/any", headers={"Accept": "application/json"})
    assert r.status_code == 401 and r.get_json() == {"error": "Logged out"}

    c.post("/login", data={"email": "s1@eventflow.test", "password": "demo1234"})
    assert c.get("/t/any").status_code == 200
    assert c.get("/t/staff").status_code == 403
    assert c.get("/t/staff", headers={"Accept": "application/json"}).get_json() == {"error": "Forbidden"}

    c.post("/logout")
    c.post("/login", data={"email": "org1@eventflow.test", "password": "demo1234"})
    assert c.get("/t/staff").status_code == 200


def test_email_case_and_whitespace_are_normalized(client):
    r = client.post("/signup", data={"name": "Dup", "email": "  S1@EventFlow.TEST ", "password": "longenough"})
    assert "An account with that email already exists." in r.get_data(as_text=True)
    r = client.post("/login", data={"email": " S2@EventFlow.Test  ", "password": "demo1234"})
    assert r.status_code == 302


def test_accented_email_is_a_different_account(client):
    for email in ("jose@eventflow.test", "josé@eventflow.test"):
        r = client.post("/signup", data={"name": "Jose", "email": email, "password": "longenough"})
        assert r.status_code == 302, email
        client.post("/logout")


def test_logout_without_csrf_token_gets_400(csrf_app):
    assert csrf_app.test_client().post("/logout").status_code == 400


def test_logged_in_page_renders_when_database_is_down(app, client, monkeypatch):
    import pymysql

    from app.auth import decorators

    assert client.post("/login", data={"email": "s1@eventflow.test", "password": "demo1234"}).status_code == 302

    def down(*a, **k):
        raise pymysql.err.OperationalError(2003, "Can't connect to MySQL server")

    monkeypatch.setattr(decorators.db, "query_one", down)
    r = client.get("/nowhere")  # a 404 page rendered through base.html
    assert r.status_code == 404  # was a 500 before the template_user guard


def test_form_error_id_goes_on_the_first_error_even_after_other_flashes(app):
    from flask import flash, render_template_string

    with app.test_request_context():
        flash("Saved.", "success")
        flash("First problem.", "error")
        flash("Second problem.", "error")
        html = render_template_string('{% from "_ui.html" import flashes %}{{ flashes() }}')
    assert html.count('id="form-error"') == 1
    assert html.index('id="form-error"') < html.index("First problem.") < html.index("Second problem.")
