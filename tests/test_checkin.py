"""M4: check-in. Typed codes, USB scanners and the webcam all post to one endpoint and one service function."""

import re

import pytest

from app import db
from app.services import checkin

QUIZ, ROBOTICS, POSTER = 1, 2, 4  # Quiz Bowl: registration. Robotics Relay: in progress (event A). Poster: finalized (event B).
SCAN_HEADERS = {"Content-Type": "application/json", "Accept": "application/json"}  # what scan.js sends (+ X-CSRFToken)


def member(token):
    return db.query_one("SELECT checked_in_at, checked_in_by FROM entry_members WHERE qr_token = %s", (token,))


@pytest.fixture
def org1(ctx, get_user):
    return get_user("org1@eventflow.test")


@pytest.fixture
def admin(ctx, get_user):
    return get_user("admin@eventflow.test")


# ---------- results ----------

def test_valid_token_checks_in_a_team_member(org1):
    r = checkin.scan(org1, ROBOTICS, "B6B6B6B6B6B6B6B6")
    assert (r["result"], r["name"], r["team"]) == ("ok", "Siri Six", "Beta")
    m = member("B6B6B6B6B6B6B6B6")
    assert m["checked_in_by"] == org1["id"] and r["checked_in_at"] == m["checked_in_at"]


def test_second_scan_is_already_and_keeps_the_original_record(org1, admin):
    first = checkin.scan(org1, ROBOTICS, "B6B6B6B6B6B6B6B6")
    before = member("B6B6B6B6B6B6B6B6")
    again = checkin.scan(admin, ROBOTICS, "B6B6B6B6B6B6B6B6")  # a different staff member
    assert again["result"] == "already" and again["checked_in_at"] == first["checked_in_at"]
    assert member("B6B6B6B6B6B6B6B6") == before and before["checked_in_by"] == org1["id"]


def test_token_from_another_competition_is_rejected_without_naming_anyone(org1):
    r = checkin.scan(org1, ROBOTICS, "E1E1E1E1E1E1E1E1")  # s1's Quiz Bowl token
    assert r == {"result": "wrong_competition"}
    assert member("E1E1E1E1E1E1E1E1")["checked_in_at"] is None


@pytest.mark.parametrize("token", ["", "XYZ", "B6B6B6B6B6B6B6B", "B6B6B6B6B6B6B6B6B", "G6B6B6B6B6B6B6B6", None])
def test_malformed_token_is_unknown(org1, token):
    assert checkin.scan(org1, ROBOTICS, token) == {"result": "unknown"}


def test_well_formed_token_nobody_holds_is_unknown(org1):
    assert checkin.scan(org1, ROBOTICS, "0000000000000000") == {"result": "unknown"}


def test_lower_case_and_whitespace_are_accepted(org1):
    assert checkin.scan(org1, ROBOTICS, "  b6b6b6b6b6b6b6b6 \n")["result"] == "ok"


# ---------- phases ----------

def test_registration_phase_is_closed(org1):
    assert checkin.scan(org1, QUIZ, "E1E1E1E1E1E1E1E1") == {"result": "closed"}
    assert member("E1E1E1E1E1E1E1E1")["checked_in_at"] is None


def test_check_in_phase_accepts_an_individual(org1, make_competition, make_entry):
    cid = make_competition("check_in")
    entry_id = make_entry(cid, ["s2@eventflow.test"], checked_in=False)
    token = db.query_one("SELECT qr_token FROM entry_members WHERE entry_id = %s", (entry_id,))["qr_token"]
    r = checkin.scan(org1, cid, token)
    assert (r["result"], r["name"], r["team"]) == ("ok", "Sara Two", None)


@pytest.mark.parametrize("token", ["F1F1F1F1F1F1F1F1", "F4F4F4F4F4F4F4F4"])  # F4 was never checked in
def test_finalized_competition_is_closed(ctx, get_user, token):
    org2 = get_user("org2@eventflow.test")
    before = member(token)
    assert checkin.scan(org2, POSTER, token) == {"result": "closed"}
    assert member(token) == before


def test_draft_competition_is_closed_for_staff(admin):
    assert checkin.scan(admin, 3, "E1E1E1E1E1E1E1E1") == {"result": "closed"}  # Spelling Bee is a draft


def test_entry_below_minimum_size_can_still_check_in(org1, make_competition, make_entry):
    cid = make_competition("in_progress", min_size=2, max_size=3)
    entry_id = make_entry(cid, ["s2@eventflow.test"], team_name="Lone", checked_in=False)
    token = db.query_one("SELECT qr_token FROM entry_members WHERE entry_id = %s", (entry_id,))["qr_token"]
    assert checkin.scan(org1, cid, token)["result"] == "ok"


# ---------- rollback ----------

def test_failure_after_the_update_rolls_it_back(org1, monkeypatch):
    def boom(cur, token):
        raise RuntimeError("read failed")
    monkeypatch.setattr(checkin, "_member", boom)
    with pytest.raises(RuntimeError):
        checkin.scan(org1, ROBOTICS, "B6B6B6B6B6B6B6B6")
    assert member("B6B6B6B6B6B6B6B6")["checked_in_at"] is None


# ---------- attendance ----------

def test_attendance_counts_and_lists_members(ctx):
    a = checkin.attendance(ROBOTICS)
    assert (a["checked_in"], a["total"]) == (4, 8)  # Alpha (3) and Solo (1) are checked in
    assert [m["name"] for m in a["members"][:4]] == ["Sara Two", "Sean Three", "Sofia Four", "Sam One"]  # Alpha, then Solo


# ---------- permissions and the HTTP path ----------

def test_assigned_organizer_scans_over_http_like_scan_js(client, login_as):
    login_as("org1@eventflow.test")
    r = client.post(f"/organizer/competitions/{ROBOTICS}/checkin", json={"token": "B5B5B5B5B5B5B5B5"}, headers=SCAN_HEADERS)
    assert r.status_code == 200
    body = r.get_json()
    assert (body["result"], body["name"], body["team"]) == ("ok", "Simon Five", "Beta")
    assert re.fullmatch(r"\w{3} \d{1,2} \w{3} \d{4}, \d{2}:\d{2}", body["checked_in_at"])  # laptop-local text, not GMT
    again = client.post(f"/organizer/competitions/{ROBOTICS}/checkin", json={"token": "b5b5b5b5b5b5b5b5"}, headers=SCAN_HEADERS)
    assert again.get_json()["result"] == "already"


def test_form_field_token_is_accepted(client, login_as):
    login_as("org1@eventflow.test")
    r = client.post(f"/organizer/competitions/{ROBOTICS}/checkin", data={"token": "B5B5B5B5B5B5B5B5"}, headers={"Accept": "application/json"})
    assert r.get_json()["result"] == "ok"


def test_json_body_that_is_not_an_object_is_unknown(client, login_as):
    login_as("org1@eventflow.test")
    r = client.post(f"/organizer/competitions/{ROBOTICS}/checkin", json=["B5B5B5B5B5B5B5B5"], headers=SCAN_HEADERS)
    assert (r.status_code, r.get_json()) == (200, {"result": "unknown"})


def test_unassigned_organizer_gets_404(client, login_as):
    login_as("org1@eventflow.test")  # event A only; Poster Contest is event B
    r = client.post(f"/organizer/competitions/{POSTER}/checkin", json={"token": "F4F4F4F4F4F4F4F4"}, headers=SCAN_HEADERS)
    assert (r.status_code, r.get_json()) == (404, {"error": "Not found"})
    assert client.get(f"/organizer/competitions/{POSTER}/checkin").status_code == 404
    r = client.post("/organizer/competitions/9999/checkin", json={"token": "F4F4F4F4F4F4F4F4"}, headers=SCAN_HEADERS)
    assert (r.status_code, r.get_json()) == (404, {"error": "Not found"})


def test_other_organizer_gets_404_on_event_a(client, login_as):
    login_as("org2@eventflow.test")
    r = client.post(f"/organizer/competitions/{ROBOTICS}/checkin", json={"token": "B5B5B5B5B5B5B5B5"}, headers=SCAN_HEADERS)
    assert r.status_code == 404


def test_student_gets_403(client, login_as):
    login_as("s5@eventflow.test")
    r = client.post(f"/organizer/competitions/{ROBOTICS}/checkin", json={"token": "B5B5B5B5B5B5B5B5"}, headers=SCAN_HEADERS)
    assert (r.status_code, r.get_json()) == (403, {"error": "Forbidden"})
    assert client.get(f"/organizer/competitions/{ROBOTICS}/checkin").status_code == 403


def test_logged_out_json_request_gets_401(client):
    r = client.post(f"/organizer/competitions/{ROBOTICS}/checkin", json={"token": "B5B5B5B5B5B5B5B5"}, headers=SCAN_HEADERS)
    assert (r.status_code, r.get_json()) == (401, {"error": "Logged out"})


def test_admin_can_scan_any_event(client, login_as):
    login_as("admin@eventflow.test")
    assert client.get(f"/organizer/competitions/{ROBOTICS}/checkin").status_code == 200
    r = client.post(f"/organizer/competitions/{ROBOTICS}/checkin", json={"token": "C7C7C7C7C7C7C7C7"}, headers=SCAN_HEADERS)
    assert r.get_json()["result"] == "ok"


def test_scan_page_shows_form_only_when_check_in_is_open(client, login_as):
    login_as("org1@eventflow.test")
    page = client.get(f"/organizer/competitions/{ROBOTICS}/checkin").get_data(as_text=True)
    assert 'id="scan-form"' in page and "vendor/html5-qrcode.min.js" in page and ">4</span> of <span class=\"ef-num\">8</span>" in page
    closed = client.get(f"/organizer/competitions/{QUIZ}/checkin").get_data(as_text=True)
    assert 'id="scan-form"' not in closed and "Check-in opens when registration closes" in closed
    listing = client.get("/organizer").get_data(as_text=True)
    assert f'href="/organizer/competitions/{ROBOTICS}/checkin"' in listing
    assert f'href="/organizer/competitions/{QUIZ}/checkin"' not in listing


# ---------- CSRF ----------

def csrf_login(c, email):
    token = re.search(r'name="csrf_token" value="([^"]+)"', c.get("/login").get_data(as_text=True)).group(1)
    c.post("/login", data={"email": email, "password": "demo1234", "csrf_token": token})


def test_scan_without_csrf_token_is_refused(csrf_app):
    c = csrf_app.test_client()
    csrf_login(c, "org1@eventflow.test")
    r = c.post(f"/organizer/competitions/{ROBOTICS}/checkin", json={"token": "B5B5B5B5B5B5B5B5"}, headers=SCAN_HEADERS)
    assert (r.status_code, r.get_json()) == (400, {"error": "Session expired; reload the page"})
    with csrf_app.app_context():
        assert db.query_one("SELECT checked_in_at FROM entry_members WHERE qr_token = 'B5B5B5B5B5B5B5B5'")["checked_in_at"] is None


def test_scan_with_the_page_csrf_token_succeeds(csrf_app):
    c = csrf_app.test_client()
    csrf_login(c, "org1@eventflow.test")
    page = c.get(f"/organizer/competitions/{ROBOTICS}/checkin").get_data(as_text=True)
    meta = re.search(r'<meta name="csrf-token" content="([^"]+)"', page).group(1)
    r = c.post(f"/organizer/competitions/{ROBOTICS}/checkin", json={"token": "B5B5B5B5B5B5B5B5"},
               headers={**SCAN_HEADERS, "X-CSRFToken": meta})
    assert r.get_json()["result"] == "ok"


def test_csrf_token_lasts_as_long_as_the_session(csrf_app):
    # A scan page left open all event day must keep working; Flask-WTF's default would expire it after an hour.
    assert csrf_app.config["WTF_CSRF_TIME_LIMIT"] is None
