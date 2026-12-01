"""The student event page after the critique round: priority order, a status index, compact panels, folded team
controls, relative deadlines and direct links. Registration rules themselves are unchanged and tested elsewhere."""

import datetime
import re

import pytest

from app import db, until

QUIZ, ROBOTICS, POSTER = 1, 2, 4  # Quiz Bowl: registration open. Robotics Relay: in progress (s5 is in team Beta). Poster: finalized.


def page(client, login_as, email, path="/events/1"):
    login_as(email)
    return client.get(path).get_data(as_text=True)


def section_ids(html):
    return [int(n) for n in re.findall(r'<section id="c-(\d+)"', html)]


def section(html, cid):
    return html.split(f'<section id="c-{cid}"')[1].split("</section>")[0]


# ---------- order and the index ----------

def test_a_students_open_registration_comes_first(client, login_as):
    html = page(client, login_as, "s5@eventflow.test")
    assert section_ids(html) == [QUIZ, ROBOTICS]  # Quiz Bowl starts later, but it is the one s5 can act on
    index = html.split('class="ef-table ef-index"')[1].split("</table>")[0]
    assert index.index(f'href="#c-{QUIZ}"') < index.index(f'href="#c-{ROBOTICS}"')  # the index follows the same order


def test_staff_and_registered_students_keep_start_time_order(client, login_as):
    assert section_ids(page(client, login_as, "org1@eventflow.test")) == [ROBOTICS, QUIZ]
    client.post("/logout")
    assert section_ids(page(client, login_as, "s1@eventflow.test")) == [ROBOTICS, QUIZ]  # s1 is in both already


def test_the_index_shows_your_status_and_the_deadline_on_every_screen_size(client, login_as):
    html = page(client, login_as, "s5@eventflow.test")
    index = html.split('class="ef-table ef-index"')[1].split("</table>")[0]
    assert 'class="hidden sm:table-cell">Your status' not in index and "<th scope=\"col\">Your status</th>" in index
    rows = {cid: index.split(f'href="#c-{cid}"')[1].split("</tr>")[0] for cid in (QUIZ, ROBOTICS)}
    assert "Registered" in rows[ROBOTICS] and "Closes" not in rows[ROBOTICS]
    assert re.search(r"Closes .*\d{4}, \d{2}:\d{2}.*\(in [67] days\)", re.sub(r"\s+", " ", rows[QUIZ]))
    assert "Registered" not in rows[QUIZ]
    # Venue and team size are not repeated in the index; they live once in each section's details.
    assert "Room 101" not in index and "Lab 2" not in index


def test_dates_include_the_year(client, login_as):
    html = page(client, login_as, "s5@eventflow.test")
    assert re.search(r"[A-Z][a-z]{2} \d{1,2} [A-Z][a-z]{2} " + str(datetime.date.today().year) + r", \d{2}:\d{2}", html)


# ---------- compact and full panels ----------

def test_panels_students_cannot_act_on_are_compact_with_details_behind_a_disclosure(client, login_as):
    html = page(client, login_as, "s5@eventflow.test")
    robotics, quiz = section(html, ROBOTICS), section(html, QUIZ)
    assert "ef-panel-compact" in robotics and "Registered" in robotics and "Next: your personal QR code" in robotics
    details = robotics.split('<details class="ef-more">')[1]
    assert "Details and phases" in robotics and "Lab 2" in details and "Check-in is when an organizer records" in details
    assert "ef-panel-compact" not in quiz and "Room 101" in quiz and "Register alone" in quiz
    assert "Create a team" not in robotics  # nothing to register for there


def test_staff_see_full_panels(client, login_as):
    html = page(client, login_as, "org1@eventflow.test")
    assert "ef-panel-compact" not in html and "Lab 2" in section(html, ROBOTICS) and "Register alone" not in html


def test_finalized_competition_is_compact_with_a_results_link(client, login_as):
    html = page(client, login_as, "s1@eventflow.test", "/events/2")
    poster = section(html, POSTER)
    assert "ef-panel-compact" in poster and f'href="/competitions/{POSTER}/results"' in poster
    assert "Registered" in poster  # s1 was in it; the registered line keeps the student oriented


# ---------- team controls ----------

def test_team_controls_are_folded_away_when_registering_alone_is_allowed(client, login_as):
    quiz = section(page(client, login_as, "s5@eventflow.test"), QUIZ)  # Quiz Bowl: alone or teams of up to 3
    assert 'action="/competitions/1/register"' in quiz  # the primary route is never hidden
    assert 'data-team-options' in quiz and "Registering with a team?" in quiz
    folded = quiz.split("data-team-options")[1]
    assert 'action="/competitions/1/teams"' in folded and 'action="/teams/join"' in folded
    assert "open>" not in quiz.split("data-team-options")[1].split("<summary")[0]  # closed until a team form fails
    assert "for example K7M2QX" in quiz and "A team is a group entering together" in quiz


def test_team_only_competition_never_hides_team_registration(client, login_as, make_competition):
    cid = make_competition("registration", min_size=2, max_size=3)
    html = section(page(client, login_as, "s5@eventflow.test"), cid)
    assert "data-team-options" not in html and f'action="/competitions/{cid}/register"' not in html
    create = html.split(f'action="/competitions/{cid}/teams"')[1].split("</form>")[0]
    assert "ef-btn-primary" in create and 'action="/teams/join"' in html  # the one blue button is Create team


def test_individual_only_competition_has_no_team_controls(client, login_as, make_competition):
    cid = make_competition("registration", min_size=1, max_size=1)
    html = section(page(client, login_as, "s5@eventflow.test"), cid)
    assert "Register alone" in html and "Create a team" not in html and "data-team-options" not in html


def test_each_competition_has_at_most_one_primary_action(client, login_as, make_competition):
    team_only = make_competition("registration", min_size=2, max_size=3)
    solo = make_competition("registration", min_size=1, max_size=1)
    html = page(client, login_as, "s5@eventflow.test")
    for cid in (QUIZ, team_only, solo):
        assert section(html, cid).count("ef-btn-primary") == 1, cid  # independent sections each have their own


# ---------- a refusal opens the disclosure ----------

def test_a_refused_team_form_opens_the_disclosure_and_keeps_the_value(client, login_as):
    login_as("s5@eventflow.test")
    r = client.post("/teams/join", data={"join_code": "zz9", "section": QUIZ}, headers={"Referer": "/events/1"})
    assert r.headers["Location"].endswith("/events/1#c-1-registration")
    quiz = section(client.get("/events/1").get_data(as_text=True), QUIZ)
    tag = re.search(r"<details[^>]*data-team-options[^>]*>", quiz).group(0)
    assert re.search(r"\sopen[\s>]", tag)  # opens by itself, so the error is not hidden
    join = quiz.split('action="/teams/join"')[1].split("</form>")[0]
    assert "That join code is not valid." in join and 'value="zz9"' in join and 'aria-invalid="true"' in join and "autofocus" in join


# ---------- home ----------

def test_home_links_the_next_open_competition_directly(client, login_as):
    html = page(client, login_as, "s5@eventflow.test", "/")
    assert 'href="/events/1#c-1"' in html and ">Quiz Bowl</a>" in html  # straight to its section
    assert 'href="/events/1"' in html  # the row still opens the event
    assert re.search(r"registration closes .*\(in [67] days\)", re.sub(r"\s+", " ", html))


# ---------- relative time and the deadline boundary ----------

@pytest.mark.parametrize("seconds, words", [
    (0, "closed"), (-5, "closed"), (1, "in under a minute"), (59, "in under a minute"), (60, "in 1 minute"),
    (119, "in 1 minute"), (3599, "in 59 minutes"), (3600, "in 1 hour"), (86399, "in 23 hours"),
    (86400, "in 1 day"), (172799, "in 1 day"), (172800, "in 2 days"), (7 * 86400, "in 7 days"),
])
def test_relative_deadline_wording(seconds, words):
    now = datetime.datetime(2026, 12, 1, 12, 0, 0)
    assert until(now + datetime.timedelta(seconds=seconds), now) == words


def test_deadline_boundary_matches_the_phase(app, client, login_as, make_competition):
    cid = make_competition("registration")
    with app.app_context(), db.transaction() as cur:
        cur.execute("UPDATE competitions SET registration_closes_at = NOW() + INTERVAL 40 SECOND, starts_at = NOW() + INTERVAL 1 DAY,"
                    " ends_at = NOW() + INTERVAL 2 DAY WHERE id = %s", (cid,))
    html = section(page(client, login_as, "s5@eventflow.test"), cid)
    assert "in under a minute" in html and f'action="/competitions/{cid}/register"' in html  # still open
    with app.app_context(), db.transaction() as cur:
        cur.execute("UPDATE competitions SET registration_closes_at = NOW() WHERE id = %s", (cid,))  # exactly now: closed
    html = section(client.get("/events/1").get_data(as_text=True), cid)
    assert f'action="/competitions/{cid}/register"' not in html and "Registration has closed." in html
    index = client.get("/events/1").get_data(as_text=True).split('class="ef-table ef-index"')[1]
    assert "Closes" not in index.split(f'href="#c-{cid}"')[1].split("</tr>")[0]


def test_summary_line_and_team_headings_name_the_competition(client, login_as):
    html = page(client, login_as, "s5@eventflow.test")
    assert "You are registered in 2 of 2 competitions" not in html  # s5 is in Robotics only
    assert re.search(r"registered in 1 of 2 competitions\. 1 is open", html)
    assert 'Create a team<span class="sr-only"> in Quiz Bowl</span>' in html
