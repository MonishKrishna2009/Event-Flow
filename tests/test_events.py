"""M2: events, competitions, publishing, forward-only edits, discovery, organizer access."""

from datetime import datetime, timedelta

import pytest
from werkzeug.exceptions import NotFound

from app import db
from app.services import events
from app.services.errors import (
    FrozenField,
    ParentEventDraft,
    PublishNeedsFutureClose,
    TimeLocked,
    ValidationError,
    WrongPhase,
)

QUIZ, ROBOTICS, SPELLING, POSTER = 1, 2, 3, 4  # seeded competition ids
EVENT_A, EVENT_B, EVENT_C = 1, 2, 3


def fmt(dt):
    return dt.strftime("%Y-%m-%dT%H:%M")


def now():
    return db.query_one("SELECT NOW() AS n")["n"]


def comp(cid):
    return db.query_one("SELECT * FROM competitions WHERE id = %s", (cid,))


def comp_form(c, **changes):
    """The edit form as a browser submits it, from a competition row."""
    form = {
        "title": c["title"], "venue": c["venue"], "description": c["description"] or "",
        "registration_closes_at": fmt(c["registration_closes_at"]), "starts_at": fmt(c["starts_at"]),
        "ends_at": fmt(c["ends_at"]), "min_size": str(c["min_size"]), "max_size": str(c["max_size"]),
        "higher_wins": str(c["higher_wins"]),
    }
    form.update(changes)
    return form


def login(client, email):
    r = client.post("/login", data={"email": email, "password": "demo1234"})
    assert r.status_code == 302, email
    return client


@pytest.fixture
def admin(ctx, get_user):
    return get_user("admin@eventflow.test")


# ---------- admin actions ----------

def test_create_update_and_publish_event(admin):
    t = now() + timedelta(days=20)
    eid = events.create_event(admin, {"title": "Maths Week", "venue": "Hall", "starts_at": fmt(t),
                                      "ends_at": fmt(t + timedelta(days=2))})
    events.update_event(admin, eid, {"title": "Maths Week 2", "venue": "Hall", "starts_at": fmt(t),
                                     "ends_at": fmt(t + timedelta(days=3)), "description": "Puzzles"})
    row = events.get_event(eid)
    assert (row["title"], row["description"], row["status"]) == ("Maths Week 2", "Puzzles", "draft")
    events.publish_event(admin, eid)
    assert events.get_event(eid)["status"] == "published"


def test_create_competition(admin):
    t = now() + timedelta(days=3)
    cid = events.create_competition(admin, EVENT_A, comp_form(comp(QUIZ), title="Chess",
                                    registration_closes_at=fmt(t), starts_at=fmt(t + timedelta(days=1)),
                                    ends_at=fmt(t + timedelta(days=1, hours=2))))
    row = comp(cid)
    assert (row["title"], row["status"], row["event_id"]) == ("Chess", "draft", EVENT_A)


def test_invalid_sizes_flash_the_check_message(app):
    c = login(app.test_client(), "admin@eventflow.test")
    with app.app_context():
        form = comp_form(comp(SPELLING), min_size="3", max_size="2")
    r = c.post(f"/admin/events/{EVENT_A}/competitions/new", data=form)
    assert r.status_code == 422
    assert "Maximum team size must be at least the minimum." in r.get_data(as_text=True)


def test_date_checks_flash_their_messages(app):
    c = login(app.test_client(), "admin@eventflow.test")
    with app.app_context():
        s = comp(SPELLING)
    bad_end = comp_form(s, ends_at=fmt(s["starts_at"] - timedelta(hours=1)))
    assert "End time must be after the start time." in c.post(f"/admin/competitions/{SPELLING}/edit", data=bad_end).get_data(as_text=True)
    bad_close = comp_form(s, registration_closes_at=fmt(s["starts_at"] + timedelta(hours=1)))
    assert "Registration must close no later than the start time." in c.post(
        f"/admin/competitions/{SPELLING}/edit", data=bad_close).get_data(as_text=True)


# ---------- publishing ----------

def test_publishing_under_a_draft_event_is_refused(admin):
    t = now() + timedelta(days=45)
    cid = events.create_competition(admin, EVENT_C, comp_form(comp(SPELLING), registration_closes_at=fmt(t),
                                    starts_at=fmt(t + timedelta(hours=1)), ends_at=fmt(t + timedelta(hours=2))))
    with pytest.raises(ParentEventDraft):
        events.publish_competition(admin, cid)


def test_publishing_after_the_close_time_is_refused(admin):
    t = now() - timedelta(hours=2)
    cid = events.create_competition(admin, EVENT_A, comp_form(comp(SPELLING), registration_closes_at=fmt(t),
                                    starts_at=fmt(t + timedelta(hours=1)), ends_at=fmt(t + timedelta(hours=5))))
    with pytest.raises(PublishNeedsFutureClose):
        events.publish_competition(admin, cid)


def test_publish_twice_is_wrong_phase(admin):
    events.publish_competition(admin, SPELLING)
    assert comp(SPELLING)["status"] == "published"
    with pytest.raises(WrongPhase):
        events.publish_competition(admin, SPELLING)
    with pytest.raises(WrongPhase):
        events.publish_event(admin, EVENT_A)


# ---------- forward-only edits ----------

def test_sizes_are_frozen_after_publishing(admin):
    with pytest.raises(FrozenField):
        events.update_competition(admin, QUIZ, comp_form(comp(QUIZ), max_size="5"))


def test_future_close_moves_to_another_future_time(admin):
    later = comp(QUIZ)["registration_closes_at"] + timedelta(days=1)
    events.update_competition(admin, QUIZ, comp_form(comp(QUIZ), registration_closes_at=fmt(later)))
    assert comp(QUIZ)["registration_closes_at"] == later.replace(second=0, microsecond=0)  # form precision


def test_future_close_cannot_move_into_the_past(admin):
    with pytest.raises(TimeLocked):
        events.update_competition(admin, QUIZ, comp_form(comp(QUIZ), registration_closes_at=fmt(now() - timedelta(minutes=5))))


def test_passed_close_submitted_unchanged_is_ignored(admin):
    before = comp(ROBOTICS)
    events.update_competition(admin, ROBOTICS, comp_form(before, title="Robotics Relay Final"))
    after = comp(ROBOTICS)
    assert after["title"] == "Robotics Relay Final"
    assert after["registration_closes_at"] == before["registration_closes_at"]  # seconds kept
    assert after["starts_at"] == before["starts_at"]


def test_stale_form_changing_a_passed_close_is_refused(admin):
    with pytest.raises(TimeLocked) as info:
        events.update_competition(admin, ROBOTICS, comp_form(comp(ROBOTICS),
                                  registration_closes_at=fmt(now() + timedelta(days=3))))
    assert info.value.message == TimeLocked.STALE


def test_registration_cannot_reopen_from_check_in(admin, make_competition):
    cid = make_competition("check_in")
    with pytest.raises(TimeLocked):
        events.update_competition(admin, cid, comp_form(comp(cid), registration_closes_at=fmt(now() + timedelta(minutes=30))))
    assert events.visible_competition(admin, cid)["phase"] == "check_in"


def test_passed_start_cannot_move(admin, make_competition):
    cid = make_competition("in_progress")
    with pytest.raises(TimeLocked) as info:
        events.update_competition(admin, cid, comp_form(comp(cid), starts_at=fmt(now() + timedelta(hours=2)),
                                  ends_at=fmt(now() + timedelta(hours=4))))
    assert info.value.message == TimeLocked.STALE
    assert events.visible_competition(admin, cid)["phase"] == "in_progress"


def test_future_start_cannot_move_into_the_past(admin):
    with pytest.raises(TimeLocked) as info:
        events.update_competition(admin, QUIZ, comp_form(comp(QUIZ), starts_at=fmt(now() - timedelta(minutes=5))))
    assert info.value.field == "starts_at"


def test_unknown_user_cannot_be_toggled(app):
    admin = login(app.test_client(), "admin@eventflow.test")
    assert admin.post("/admin/users/9999/active", data={"active": "0"}).status_code == 404


def test_close_registration_now_moves_to_check_in(admin):
    events.close_registration_now(admin, QUIZ)
    assert events.visible_competition(admin, QUIZ)["phase"] == "check_in"
    with pytest.raises(WrongPhase):
        events.close_registration_now(admin, QUIZ)  # no longer in registration


def test_ends_at_can_change_after_it_has_passed(admin, make_competition):
    cid = make_competition("in_progress", ends_at_offset="-30 MINUTE")
    later = now() + timedelta(hours=1)
    events.update_competition(admin, cid, comp_form(comp(cid), ends_at=fmt(later)))
    assert comp(cid)["ends_at"] == later.replace(second=0, microsecond=0)


def test_title_only_edit_keeps_stored_seconds(admin):
    with db.transaction() as cur:
        cur.execute(
            # fixed :17 seconds (NOW() + 17 SECOND lands on :00 once a minute)
            "UPDATE competitions SET registration_closes_at = TIMESTAMP(CURDATE() + INTERVAL 7 DAY, '10:00:17'),"
            " starts_at = TIMESTAMP(CURDATE() + INTERVAL 10 DAY, '10:00:17'),"
            " ends_at = TIMESTAMP(CURDATE() + INTERVAL 10 DAY, '13:00:17') WHERE id = %s", (QUIZ,))
    before = comp(QUIZ)
    assert before["starts_at"].second != 0
    events.update_competition(admin, QUIZ, comp_form(before, title="Quiz Bowl Cup"))
    after = comp(QUIZ)
    assert after["title"] == "Quiz Bowl Cup"
    for name in ("registration_closes_at", "starts_at", "ends_at"):
        assert after[name] == before[name], name


def test_finalized_competition_cannot_be_edited(admin):
    with pytest.raises(WrongPhase):
        events.update_competition(admin, POSTER, comp_form(comp(POSTER), title="Changed"))


# ---------- phase rules at the boundaries ----------

def test_phase_boundaries():
    t = datetime(2026, 12, 1, 12, 0, 0)
    row = {"status": "published", "registration_closes_at": t, "starts_at": t + timedelta(hours=1)}
    assert db.phase({**row, "now": t - timedelta(seconds=1)}) == "registration"
    assert db.phase({**row, "now": t}) == "check_in"  # NOW() == closes: registration is over
    assert db.phase({**row, "now": t + timedelta(hours=1) - timedelta(seconds=1)}) == "check_in"
    assert db.phase({**row, "now": t + timedelta(hours=1)}) == "in_progress"  # NOW() == starts
    assert db.phase({**row, "status": "draft", "now": t}) == "draft"
    assert db.phase({**row, "status": "finalized", "now": t}) == "finalized"


# ---------- discovery and visibility ----------

def test_discovery_lists(app):
    c = login(app.test_client(), "s1@eventflow.test")
    home = c.get("/").get_data(as_text=True)
    assert "Spring Science Fair" in home and "Winter Arts Day" not in home and "Sports Day" not in home
    assert "Quiz Bowl" in home  # the next open registration deadline
    past = c.get("/events/past").get_data(as_text=True)
    assert "Winter Arts Day" in past and "Spring Science Fair" not in past
    detail = c.get(f"/events/{EVENT_A}").get_data(as_text=True)
    assert "Quiz Bowl" in detail and "Robotics Relay" in detail and "Spelling Bee" not in detail


def test_drafts_are_not_found_for_students(app, get_user):
    c = login(app.test_client(), "s1@eventflow.test")
    assert c.get(f"/events/{EVENT_C}").status_code == 404
    with app.app_context():
        with pytest.raises(NotFound):
            events.visible_competition(get_user("s1@eventflow.test"), SPELLING)
        assert events.visible_competition(get_user("s1@eventflow.test"), QUIZ)["phase"] == "registration"
    admin = login(app.test_client(), "admin@eventflow.test")
    assert admin.get(f"/events/{EVENT_C}").status_code == 200


def test_admin_events_lists_drafts(app):
    page = login(app.test_client(), "admin@eventflow.test").get("/admin/events").get_data(as_text=True)
    assert "Spelling Bee" in page and "Sports Day" in page


def test_organizer_sees_only_assigned_competitions(app):
    org1 = login(app.test_client(), "org1@eventflow.test").get("/organizer").get_data(as_text=True)
    assert "Robotics Relay" in org1 and "Quiz Bowl" in org1 and "Poster Contest" not in org1
    assert "Spelling Bee" not in org1  # drafts are not listed
    org2 = login(app.test_client(), "org2@eventflow.test").get("/organizer").get_data(as_text=True)
    assert "Poster Contest" in org2 and "Robotics Relay" not in org2


# ---------- access control ----------

def test_require_manager(ctx, get_user):
    with pytest.raises(NotFound):
        events.require_manager(get_user("org2@eventflow.test"), EVENT_A)
    events.require_manager(get_user("org1@eventflow.test"), EVENT_A)
    events.require_manager(get_user("admin@eventflow.test"), EVENT_A)
    with pytest.raises(NotFound):
        events.event_id_for_competition(9999)
    assert events.event_id_for_competition(ROBOTICS) == EVENT_A


def test_role_boundaries_on_real_routes(app):
    anon = app.test_client()
    assert anon.get("/").headers["Location"] == "/login"
    assert anon.get("/admin/events").headers["Location"] == "/login"

    student = login(app.test_client(), "s1@eventflow.test")
    assert student.get("/organizer").status_code == 403
    assert student.get("/admin/events").status_code == 403

    org1 = login(app.test_client(), "org1@eventflow.test")
    assert org1.get("/organizer").status_code == 200
    for url in ("/admin/events", "/admin/users", "/admin/events/new", f"/admin/competitions/{QUIZ}/edit"):
        assert org1.get(url).status_code == 403, url
    for url in (f"/admin/events/{EVENT_A}/publish", f"/admin/competitions/{SPELLING}/publish",
                f"/admin/competitions/{QUIZ}/close-registration", f"/admin/events/{EVENT_A}/organizers",
                "/admin/users/4/active"):
        assert org1.post(url, data={"user_id": "3", "action": "assign", "active": "0"}).status_code == 403, url
        assert student.post(url, data={"user_id": "3", "action": "assign", "active": "0"}).status_code == 403, url
    with app.app_context():
        assert comp(SPELLING)["status"] == "draft" and comp(QUIZ)["registration_closes_at"] > now()


def test_unknown_ids_are_not_found(app):
    admin = login(app.test_client(), "admin@eventflow.test")
    assert admin.get("/admin/competitions/9999/edit").status_code == 404
    assert admin.get("/admin/events/9999/edit").status_code == 404
    assert admin.get("/events/9999").status_code == 404


def test_assign_and_unassign_take_effect_at_once(app, get_user):
    admin = login(app.test_client(), "admin@eventflow.test")
    admin.post(f"/admin/events/{EVENT_A}/organizers", data={"user_id": "3", "action": "assign"})
    with app.app_context():
        events.require_manager(get_user("org2@eventflow.test"), EVENT_A)
    admin.post(f"/admin/events/{EVENT_A}/organizers", data={"user_id": "3", "action": "unassign"})
    with app.app_context(), pytest.raises(NotFound):
        events.require_manager(get_user("org2@eventflow.test"), EVENT_A)


def test_only_organizer_accounts_can_be_assigned(admin):
    with pytest.raises(ValidationError):
        events.assign_organizer(admin, EVENT_A, 4)  # s1 is a student


def test_admin_cannot_deactivate_self(app, get_user):
    admin = login(app.test_client(), "admin@eventflow.test")
    r = admin.post("/admin/users/1/active", data={"active": "0"}, follow_redirects=True)
    assert "You cannot deactivate your own account." in r.get_data(as_text=True)
    with app.app_context():
        assert get_user("admin@eventflow.test")["is_active"] == 1
