"""M3a: register alone, withdraw, My entries and the member's QR image."""

import re

import pytest
from werkzeug.exceptions import NotFound

from app import db
from app.services import registration
from app.services.errors import (
    AlreadyRegistered,
    RegistrationClosed,
    TeamRequired,
    TryAgain,
)

QUIZ, ROBOTICS, SPELLING, POSTER = 1, 2, 3, 4  # seeded competition ids
S1_QUIZ_ENTRY, S1_POSTER_ENTRY = 1, 6
S1_QUIZ_TOKEN = "E1E1E1E1E1E1E1E1"


def count(sql, args=None):
    return db.query_one("SELECT COUNT(*) AS n FROM " + sql, args)["n"]


@pytest.fixture
def s1(ctx, get_user):
    return get_user("s1@eventflow.test")


@pytest.fixture
def s2(ctx, get_user):
    return get_user("s2@eventflow.test")


# ---------- registering ----------

def test_register_alone_creates_one_entry_with_one_member(s2):
    entry_id = registration.register_individual(s2, QUIZ)
    entry = db.query_one("SELECT * FROM entries WHERE id = %s", (entry_id,))
    assert entry["competition_id"] == QUIZ and entry["team_name"] is None and entry["join_code"] is None
    members = db.query("SELECT * FROM entry_members WHERE entry_id = %s", (entry_id,))
    assert [m["user_id"] for m in members] == [s2["id"]]
    assert re.fullmatch(r"[0-9A-F]{16}", members[0]["qr_token"])


def test_register_twice_is_refused_and_changes_nothing(s1):
    before = count("entries")
    with pytest.raises(AlreadyRegistered) as e:
        registration.register_individual(s1, QUIZ)
    assert e.value.message == "You are already registered in this competition."
    assert count("entries") == before


def test_register_twice_over_http_flashes_instead_of_500(client, login_as):
    login_as("s1@eventflow.test")
    r = client.post(f"/competitions/{QUIZ}/register", headers={"Referer": "/events/1"})
    assert r.status_code == 302 and r.headers["Location"].endswith("/events/1")
    assert "You are already registered in this competition." in client.get("/events/1").get_data(as_text=True)


@pytest.mark.parametrize("phase", ["check_in", "in_progress"])
def test_register_after_closing_time_is_refused(s2, make_competition, phase):
    cid = make_competition(phase)
    with pytest.raises(RegistrationClosed):
        registration.register_individual(s2, cid)
    assert count("entries WHERE competition_id = %s", (cid,)) == 0


def test_registration_closes_at_its_exact_closing_time(s2, make_competition):
    cid = make_competition("registration")
    with db.transaction() as cur:
        cur.execute("UPDATE competitions SET registration_closes_at = NOW() WHERE id = %s", (cid,))
    with pytest.raises(RegistrationClosed):
        registration.register_individual(s2, cid)


def test_team_only_competition_refuses_individuals(s2, make_competition):
    cid = make_competition("registration", min_size=2)
    with pytest.raises(TeamRequired):
        registration.register_individual(s2, cid)
    assert count("entries WHERE competition_id = %s", (cid,)) == 0


def test_draft_competition_is_404(client, login_as):
    login_as("s2@eventflow.test")
    assert client.post(f"/competitions/{SPELLING}/register").status_code == 404
    assert client.post("/competitions/9999/register").status_code == 404


def test_published_competition_of_a_draft_event_is_404(s2):
    with db.transaction() as cur:
        cur.execute(
            "INSERT INTO competitions (event_id, title, venue, registration_closes_at, starts_at, ends_at,"
            " min_size, max_size, higher_wins, status) VALUES (3, 'Hidden', 'Field', NOW() + INTERVAL 1 DAY,"
            " NOW() + INTERVAL 2 DAY, NOW() + INTERVAL 3 DAY, 1, 1, 1, 'published')"
        )
        cid = cur.lastrowid
    with pytest.raises(NotFound):
        registration.register_individual(s2, cid)


@pytest.mark.parametrize("email", ["admin@eventflow.test", "org1@eventflow.test"])
def test_staff_cannot_register_withdraw_or_open_my_entries(client, login_as, email):
    login_as(email)
    assert client.post(f"/competitions/{QUIZ}/register").status_code == 403
    assert client.post(f"/entries/{S1_QUIZ_ENTRY}/leave").status_code == 403
    assert client.get("/me/entries").status_code == 403
    assert client.get(f"/me/qr/{S1_QUIZ_TOKEN}.png").status_code == 403


def test_logged_out_visitor_is_sent_to_login(client):
    for r in (client.post(f"/competitions/{QUIZ}/register"), client.get("/me/entries")):
        assert r.status_code == 302 and r.headers["Location"].endswith("/login")


def test_register_over_http_lands_on_the_new_entry(client, login_as):
    login_as("s2@eventflow.test")
    r = client.post(f"/competitions/{QUIZ}/register")
    assert r.status_code == 302 and re.search(r"/me/entries\?new=\d+$", r.headers["Location"])
    page = client.get(r.headers["Location"]).get_data(as_text=True)
    assert "You&#39;re registered for Quiz Bowl." in page and page.count("ef-entry-new") == 1


# ---------- withdrawing ----------

def test_withdraw_deletes_the_member_and_the_entry(s1):
    assert registration.leave(s1, S1_QUIZ_ENTRY) == ("Quiz Bowl", None)
    assert count("entry_members WHERE entry_id = %s", (S1_QUIZ_ENTRY,)) == 0
    assert count("entries WHERE id = %s", (S1_QUIZ_ENTRY,)) == 0


def test_withdraw_then_register_again(s1):
    registration.leave(s1, S1_QUIZ_ENTRY)
    entry_id = registration.register_individual(s1, QUIZ)
    assert count("entry_members WHERE entry_id = %s AND user_id = %s", (entry_id, s1["id"])) == 1


def test_withdraw_after_closing_time_is_refused(s2, make_competition, make_entry):
    cid = make_competition("check_in")
    entry_id = make_entry(cid, ["s2@eventflow.test"], checked_in=False)
    with pytest.raises(RegistrationClosed):
        registration.leave(s2, entry_id)
    assert count("entry_members WHERE entry_id = %s", (entry_id,)) == 1


def test_withdrawing_someone_elses_entry_is_404(s2):
    with pytest.raises(NotFound):
        registration.leave(s2, S1_QUIZ_ENTRY)
    # A closed competition answers the same way, so the phase does not reveal the entry exists.
    with pytest.raises(NotFound):
        registration.leave(s2, S1_POSTER_ENTRY)
    assert count("entry_members WHERE entry_id IN (%s, %s)", (S1_QUIZ_ENTRY, S1_POSTER_ENTRY)) == 2


def test_withdraw_unknown_or_foreign_entry_over_http_is_404(client, login_as):
    login_as("s2@eventflow.test")
    assert client.post("/entries/9999/leave").status_code == 404
    assert client.post(f"/entries/{S1_QUIZ_ENTRY}/leave").status_code == 404


def test_withdraw_over_http(client, login_as):
    login_as("s1@eventflow.test")
    r = client.post(f"/entries/{S1_QUIZ_ENTRY}/leave")
    assert r.status_code == 302 and r.headers["Location"].endswith("/me/entries")
    assert "You have withdrawn from Quiz Bowl." in client.get("/me/entries").get_data(as_text=True)


# ---------- rollback ----------

def test_failed_member_insert_rolls_back_the_entry(s2, monkeypatch):
    monkeypatch.setattr(registration, "new_token", lambda: S1_QUIZ_TOKEN)
    before = count("entries")
    with pytest.raises(TryAgain):
        registration.register_individual(s2, QUIZ)
    assert count("entries") == before
    assert count("entries e WHERE NOT EXISTS (SELECT 1 FROM entry_members m WHERE m.entry_id = e.id)") == 0


# ---------- My entries and QR ----------

def test_qr_image_is_only_served_to_its_owner(client, login_as):
    login_as("s2@eventflow.test")
    assert client.get(f"/me/qr/{S1_QUIZ_TOKEN}.png").status_code == 404
    client.post("/logout")
    login_as("s1@eventflow.test")
    r = client.get(f"/me/qr/{S1_QUIZ_TOKEN}.png")
    assert r.status_code == 200 and r.mimetype == "image/png" and r.data[:8] == b"\x89PNG\r\n\x1a\n"


def test_my_entries_lists_only_the_callers_entries(s1, s2):
    assert {e["entry_id"] for e in registration.my_entries(s2)} == {2, 7}
    rows = registration.my_entries(s1)
    assert [e["title"] for e in rows] == ["Robotics Relay", "Quiz Bowl", "Poster Contest"]  # active by start, then finalized
    assert {e["qr_token"] for e in rows} == {"D1D1D1D1D1D1D1D1", S1_QUIZ_TOKEN, "F1F1F1F1F1F1F1F1"}


def test_my_entries_page(client, login_as):
    login_as("s1@eventflow.test")
    page = client.get("/me/entries").get_data(as_text=True)
    assert S1_QUIZ_TOKEN in page and "Solo" in page
    assert "S2L222" not in page  # join code hidden once registration has closed
    assert "This entry will not be ranked." in page  # Solo has 1 member, minimum 2
    assert f'action="/entries/{S1_QUIZ_ENTRY}/leave"' in page  # individual, registration open
    assert 'action="/entries/5/leave"' not in page  # Robotics Relay is in progress: leaving is closed
    assert "F1F1F1F1F1F1F1F1.png" not in page  # finalized: no code to show
    client.post("/logout")
    login_as("s2@eventflow.test")
    page = client.get("/me/entries").get_data(as_text=True)
    assert S1_QUIZ_TOKEN not in page and "Solo" not in page


def test_event_page_shows_registered_and_unregistered_states(client, login_as):
    login_as("s1@eventflow.test")
    page = client.get("/events/1").get_data(as_text=True)
    assert "<span>Registered</span>" in page and f'action="/competitions/{QUIZ}/register"' not in page
    client.post("/logout")
    login_as("s2@eventflow.test")
    page = client.get("/events/1").get_data(as_text=True)
    assert f'action="/competitions/{QUIZ}/register"' in page and "<span>Registered</span>" in page  # s2 is in Robotics
    assert f'action="/competitions/{ROBOTICS}/register"' not in page
    client.post("/logout")
    login_as("admin@eventflow.test")
    assert "/register" not in client.get("/events/1").get_data(as_text=True)
