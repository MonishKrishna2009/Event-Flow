"""M3b: create a team, join with a code, leave, team visibility on My entries and the event page."""

import re

import pytest
from werkzeug.exceptions import NotFound

from app import db
from app.services import registration
from app.services.errors import (
    AlreadyRegistered,
    ConstraintViolated,
    IndividualOnly,
    InvalidJoinCode,
    RegistrationClosed,
    TeamFull,
    TeamNameTaken,
    TryAgain,
    ValidationError,
)

QUIZ, ROBOTICS = 1, 2  # Quiz Bowl: registration open, min 1, max 3. Robotics Relay: in progress.
S1_QUIZ_TOKEN = "E1E1E1E1E1E1E1E1"


def count(sql, args=None):
    return db.query_one("SELECT COUNT(*) AS n FROM " + sql, args)["n"]


@pytest.fixture
def users(ctx, get_user):
    return {f"s{i}": get_user(f"s{i}@eventflow.test") for i in range(1, 9)}


# ---------- creating a team ----------

def test_create_team(users):
    entry_id, code = registration.create_team(users["s2"], QUIZ, "  Nova  ")
    assert re.fullmatch(f"[{registration.JOIN_CODE_ALPHABET}]{{6}}", code)
    entry = db.query_one("SELECT * FROM entries WHERE id = %s", (entry_id,))
    assert (entry["team_name"], entry["join_code"], entry["competition_id"]) == ("Nova", code, QUIZ)
    assert [m["user_id"] for m in db.query("SELECT user_id FROM entry_members WHERE entry_id = %s", (entry_id,))] == [
        users["s2"]["id"]
    ]


def test_duplicate_team_name_is_refused(users):
    registration.create_team(users["s2"], QUIZ, "Nova")
    with pytest.raises(TeamNameTaken) as e:
        registration.create_team(users["s3"], QUIZ, "Nova")
    assert e.value.message == "A team with that name already exists in this competition."
    assert count("entry_members WHERE user_id = %s AND competition_id = %s", (users["s3"]["id"], QUIZ)) == 0


def test_individual_only_competition_refuses_teams(users, make_competition):
    cid = make_competition("registration", min_size=1, max_size=1)
    with pytest.raises(IndividualOnly):
        registration.create_team(users["s2"], cid, "Nova")


@pytest.mark.parametrize("name", ["", "   ", "x" * 61])
def test_team_name_must_be_1_to_60_characters(users, name):
    with pytest.raises(ValidationError) as e:
        registration.create_team(users["s2"], QUIZ, name)
    assert (e.value.message, e.value.field) == ("Team name must be 1–60 characters.", "team_name")


def test_create_team_after_closing_time_is_refused(users, make_competition):
    cid = make_competition("check_in")
    with pytest.raises(RegistrationClosed):
        registration.create_team(users["s2"], cid, "Nova")


def test_create_team_in_a_draft_competition_is_404(client, login_as):
    login_as("s2@eventflow.test")
    assert client.post("/competitions/3/teams", data={"team_name": "Nova"}).status_code == 404


def test_failed_first_member_rolls_back_the_new_team(users, monkeypatch):
    # The token clash happens on the member insert, after the entry insert, so this proves the pair is atomic.
    monkeypatch.setattr(registration, "new_token", lambda: S1_QUIZ_TOKEN)
    before = count("entries")
    with pytest.raises(TryAgain):
        registration.create_team(users["s2"], QUIZ, "Nova")
    assert count("entries") == before and count("entries WHERE team_name = 'Nova'") == 0


def test_join_code_clash_is_try_again(users, monkeypatch):
    monkeypatch.setattr(registration, "new_join_code", lambda: "ALPHA2")  # seeded Robotics Relay code
    with pytest.raises(TryAgain):
        registration.create_team(users["s2"], QUIZ, "Nova")


# ---------- one entry per student per competition, across entry types ----------

def test_individual_cannot_also_create_or_join_a_team(users, make_team):
    _, code = make_team(QUIZ, ["s2@eventflow.test"], "Nova")
    with pytest.raises(AlreadyRegistered):
        registration.create_team(users["s1"], QUIZ, "Comet")  # s1 is registered alone in Quiz Bowl
    with pytest.raises(AlreadyRegistered):
        registration.join_team(users["s1"], code)
    assert count("entries WHERE team_name = 'Comet'") == 0


def test_team_member_cannot_register_alone_or_start_another_team(users, make_team):
    make_team(QUIZ, ["s2@eventflow.test"], "Nova")
    with pytest.raises(AlreadyRegistered):
        registration.register_individual(users["s2"], QUIZ)
    with pytest.raises(AlreadyRegistered):
        registration.create_team(users["s2"], QUIZ, "Comet")


# ---------- join codes ----------

@pytest.mark.parametrize("code", ["", "ABC", "ABCDEFG", "ALPHA0", "AB-CD2"])
def test_badly_formed_code_is_a_validation_error(users, code):
    with pytest.raises(ValidationError) as e:
        registration.join_team(users["s2"], code)
    assert (e.value.message, e.value.field) == ("That join code is not valid.", "join_code")


def test_unknown_code_is_invalid(users):
    with pytest.raises(InvalidJoinCode) as e:
        registration.join_team(users["s2"], "ZZZZZZ")
    assert e.value.message == "That join code is not valid."


def test_code_is_case_and_space_tolerant(users, make_team):
    nova, code = make_team(QUIZ, ["s2@eventflow.test"], "Nova")
    assert registration.join_team(users["s3"], f"  {code.lower()} ") == nova


# ---------- joining ----------

def test_join_full_team_is_refused(users, make_team):
    nova, code = make_team(QUIZ, ["s2@eventflow.test", "s3@eventflow.test", "s4@eventflow.test"], "Nova")
    with pytest.raises(TeamFull) as e:
        registration.join_team(users["s5"], code)
    assert e.value.message == "This team is full."
    assert count("entry_members WHERE entry_id = %s", (nova,)) == 3


def test_join_second_team_in_same_competition_is_refused(users, make_team):
    _, nova = make_team(QUIZ, ["s2@eventflow.test"], "Nova")
    make_team(QUIZ, ["s3@eventflow.test"], "Comet")
    with pytest.raises(AlreadyRegistered):
        registration.join_team(users["s3"], nova)


def test_already_registered_is_reported_before_a_full_team(users, make_team):
    _, code = make_team(QUIZ, ["s2@eventflow.test", "s3@eventflow.test", "s4@eventflow.test"], "Nova")
    with pytest.raises(AlreadyRegistered):  # s1 is registered alone; the full team must not hide that
        registration.join_team(users["s1"], code)


def test_joining_own_team_again_is_refused(users, make_team):
    nova, code = make_team(QUIZ, ["s2@eventflow.test", "s3@eventflow.test"], "Nova")
    with pytest.raises(AlreadyRegistered):
        registration.join_team(users["s3"], code)
    assert count("entry_members WHERE entry_id = %s", (nova,)) == 2


def test_join_after_closing_time_is_refused(users, make_competition, make_entry):
    cid = make_competition("check_in", max_size=3)
    entry_id = make_entry(cid, ["s2@eventflow.test"], team_name="Late", checked_in=False)
    code = db.query_one("SELECT join_code FROM entries WHERE id = %s", (entry_id,))["join_code"]
    with pytest.raises(RegistrationClosed):
        registration.join_team(users["s3"], code)


def test_every_member_sees_the_team_on_my_entries(app, client, login_as, make_team):
    nova, code = make_team(QUIZ, ["s2@eventflow.test", "s3@eventflow.test"], "Nova")
    for email in ("s2@eventflow.test", "s3@eventflow.test"):
        login_as(email)
        page = client.get("/me/entries").get_data(as_text=True)
        assert code in page and "Sara Two" in page and "Sean Three" in page and "2 of 3 members" in page
        assert f'action="/entries/{nova}/leave"' in page and "Leave team" in page  # registration open
        with app.app_context():  # its own context: a shared one would leak the cached user into client requests
            own = db.query_one(
                "SELECT m.qr_token FROM entry_members m JOIN users u ON u.id = m.user_id"
                " WHERE m.entry_id = %s AND u.email = %s",
                (nova, email),
            )["qr_token"]
        assert f"/me/qr/{own}.png" in page  # CUJ 2: each member sees their own QR code
        client.post("/logout")
    login_as("s4@eventflow.test")  # not in Nova
    page = client.get("/me/entries").get_data(as_text=True)
    assert code not in page and "Nova" not in page


# ---------- leaving ----------

def test_member_leaving_keeps_the_team(users, make_team):
    nova, _ = make_team(QUIZ, ["s2@eventflow.test", "s3@eventflow.test"], "Nova")
    assert registration.leave(users["s3"], nova) == ("Quiz Bowl", "Nova")
    assert count("entries WHERE id = %s", (nova,)) == 1
    assert [m["user_id"] for m in db.query("SELECT user_id FROM entry_members WHERE entry_id = %s", (nova,))] == [
        users["s2"]["id"]
    ]


def test_last_member_leaving_deletes_the_team(users, make_team):
    nova, _ = make_team(QUIZ, ["s2@eventflow.test", "s3@eventflow.test"], "Nova")
    registration.leave(users["s2"], nova)
    registration.leave(users["s3"], nova)
    assert count("entries WHERE id = %s", (nova,)) == 0 and count("entry_members WHERE entry_id = %s", (nova,)) == 0


def test_leaving_a_team_you_are_not_in_is_404(users, make_team):
    nova, _ = make_team(QUIZ, ["s2@eventflow.test"], "Nova")
    with pytest.raises(NotFound):
        registration.leave(users["s3"], nova)
    with pytest.raises(NotFound):
        registration.leave(users["s1"], 2)  # Alpha, in progress: still 404, never "closed"


def test_leaving_a_team_after_closing_is_refused(users):
    with pytest.raises(RegistrationClosed):
        registration.leave(users["s2"], 2)  # s2 is in Alpha; Robotics Relay is in progress
    assert count("entry_members WHERE entry_id = 2") == 3


def test_failed_leave_rolls_back_the_member_delete(users, make_entry):
    # A score row references the entry, so deleting the now-empty entry fails (1451) after the member delete.
    entry_id = make_entry(QUIZ, ["s2@eventflow.test"], team_name="Ghost", checked_in=False, score=10)
    with pytest.raises(ConstraintViolated) as e:
        registration.leave(users["s2"], entry_id)
    assert e.value.message == "This record is still in use."
    assert count("entries WHERE id = %s", (entry_id,)) == 1
    assert count("entry_members WHERE entry_id = %s", (entry_id,)) == 1


def test_name_freed_by_a_deleted_team_can_be_reused(users, make_team):
    nova, _ = make_team(QUIZ, ["s2@eventflow.test"], "Nova")
    registration.leave(users["s2"], nova)
    registration.create_team(users["s3"], QUIZ, "Nova")


# ---------- over HTTP ----------

@pytest.mark.parametrize("email", ["admin@eventflow.test", "org1@eventflow.test"])
def test_staff_cannot_create_or_join(client, login_as, email):
    login_as(email)
    assert client.post(f"/competitions/{QUIZ}/teams", data={"team_name": "Staff"}).status_code == 403
    assert client.post("/teams/join", data={"join_code": "ALPHA2"}).status_code == 403


def test_create_and_join_over_http(client, login_as):
    login_as("s2@eventflow.test")
    r = client.post(f"/competitions/{QUIZ}/teams", data={"team_name": "Nova", "section": QUIZ})
    assert r.status_code == 302 and re.search(r"/me/entries\?new=\d+$", r.headers["Location"])
    page = client.get(r.headers["Location"]).get_data(as_text=True)
    code = re.search(r"Share join code ([A-Z0-9]{6})", page).group(1)
    assert "You created team Nova in Quiz Bowl." in page
    client.post("/logout")
    login_as("s3@eventflow.test")
    r = client.post("/teams/join", data={"join_code": code.lower(), "section": QUIZ})
    assert "You joined team Nova in Quiz Bowl." in client.get(r.headers["Location"]).get_data(as_text=True)
    page = client.get("/events/1").get_data(as_text=True)
    assert "Team Nova · 2 of 3 members" in page and 'action="/teams/join"' not in page.split('id="c-1-registration"')[1]


def test_refusal_is_shown_in_its_section_with_the_value_kept(client, login_as):
    login_as("s2@eventflow.test")
    r = client.post("/teams/join", data={"join_code": "zzzzzz", "section": QUIZ}, headers={"Referer": "/events/1"})
    assert r.headers["Location"].endswith("/events/1#c-1-registration")
    page = client.get("/events/1").get_data(as_text=True)
    block = page.split('id="c-1-registration"')[1]
    assert "That join code is not valid." in block and 'value="zzzzzz"' in block and 'aria-invalid="true"' in block
    join_form = block.split('action="/teams/join"')[1].split("</form>")[0]
    assert "That join code is not valid." in join_form  # the alert sits in the form that failed
    assert "That join code is not valid." not in client.get("/events/1").get_data(as_text=True)  # shown once


def test_closed_refusal_from_a_team_form_shows_in_its_section(client, login_as, make_competition):
    cid = make_competition("check_in", max_size=3)  # on event 1
    login_as("s2@eventflow.test")
    client.post(f"/competitions/{cid}/teams", data={"team_name": "Late", "section": cid}, headers={"Referer": "/events/1"})
    block = client.get("/events/1").get_data(as_text=True).split(f'id="c-{cid}-registration"')[1].split("</section>")[0]
    assert "Registration for this competition is closed." in block


def test_already_registered_refusal_from_a_team_form_shows_in_its_section(client, login_as):
    login_as("s1@eventflow.test")  # registered alone in Quiz Bowl
    client.post(f"/competitions/{QUIZ}/teams", data={"team_name": "Comet", "section": QUIZ}, headers={"Referer": "/events/1"})
    block = client.get("/events/1").get_data(as_text=True).split('id="c-1-registration"')[1].split("</section>")[0]
    assert "You are already registered in this competition." in block and "<span>Registered</span>" in block


def test_refusal_without_referer_falls_back_to_a_flash(client, login_as):
    login_as("s2@eventflow.test")
    r = client.post("/teams/join", data={"join_code": "ZZZZZZ", "section": QUIZ})  # no Referer header
    assert r.headers["Location"].endswith("/")
    assert "That join code is not valid." in client.get("/").get_data(as_text=True)
    assert "That join code is not valid." not in client.get("/events/1").get_data(as_text=True)  # nothing left behind


def test_event_page_offers_the_options_the_competition_allows(client, login_as, make_competition):
    team_only = make_competition("registration", min_size=2, max_size=3)
    login_as("s2@eventflow.test")
    page = client.get("/events/1").get_data(as_text=True)
    quiz = page.split('id="c-1-registration"')[1].split("</section>")[0]
    assert all(a in quiz for a in ('action="/competitions/1/register"', 'action="/competitions/1/teams"', 'action="/teams/join"'))
    team = page.split(f'id="c-{team_only}-registration"')[1].split("</section>")[0]
    assert f'action="/competitions/{team_only}/register"' not in team and f'action="/competitions/{team_only}/teams"' in team
    assert "fewer than 2 members when registration closes is not ranked" in team


def test_below_minimum_warning_on_my_entries(client, login_as, make_competition, make_team):
    cid = make_competition("registration", min_size=2, max_size=3)
    make_team(cid, ["s2@eventflow.test"], "Nova")
    login_as("s2@eventflow.test")
    page = client.get("/me/entries").get_data(as_text=True)
    assert "Below the minimum team size of 2. This entry will not be ranked." in page and "1 of 3 members · minimum 2" in page
