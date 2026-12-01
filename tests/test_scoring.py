"""M5: scores, did not compete, ranking (from the SQL views), finalize with certificate rows, results access."""

from decimal import Decimal

import pytest
from werkzeug.exceptions import NotFound

from app import db
from app.services import checkin, scoring
from app.services.errors import (
    FinalizeFailed,
    NotRankable,
    UnscoredEntries,
    ValidationError,
    WrongPhase,
)

QUIZ, ROBOTICS, SPELLING, POSTER = 1, 2, 3, 4
ALPHA, BETA, GAMMA, SOLO = 2, 3, 4, 5  # Robotics Relay entries (lower score wins, min 2)
S = {i: f"s{i}@eventflow.test" for i in range(1, 9)}


@pytest.fixture
def org1(ctx, get_user):
    return get_user("org1@eventflow.test")


def ranks(cid):
    return {r["entry_id"]: r["entry_rank"] for r in db.query("SELECT entry_id, entry_rank FROM v_ranking WHERE competition_id = %s", (cid,))}


def certs(cid, kind=None):
    sql = "SELECT user_id, entry_id, kind, verification_code FROM certificates WHERE competition_id = %s"
    return list(db.query(sql + (" AND kind = %s" if kind else ""), (cid, kind) if kind else (cid,)))


def user_id(email):
    return db.query_one("SELECT id FROM users WHERE email = %s", (email,))["id"]


def build(make_competition, make_entry, higher_wins, scores, **comp):
    """One individual entry per score (s1, s2, ...), all checked in. Returns (competition id, [entry ids])."""
    cid = make_competition("in_progress", higher_wins=higher_wins, **comp)
    return cid, [make_entry(cid, [S[i + 1]], score=s) for i, s in enumerate(scores)]


# ---------- ranking (v_ranking) ----------

@pytest.mark.parametrize("higher_wins, scores", [(True, [90, 90, 80]), (False, [10, 10, 20])])
def test_ties_rank_1_1_3_in_either_direction(ctx, make_competition, make_entry, higher_wins, scores):
    cid, (a, b, c) = build(make_competition, make_entry, higher_wins, scores)
    assert ranks(cid) == {a: 1, b: 1, c: 3}


def test_changing_a_score_changes_the_ranking(org1, make_competition, make_entry):
    cid, (a, b) = build(make_competition, make_entry, True, [50, 40])
    assert ranks(cid) == {a: 1, b: 2}
    scoring.set_score(org1, cid, b, "60.5")
    assert ranks(cid) == {a: 2, b: 1}


def test_ranks_1_2_3_3_all_four_get_placement(org1, make_competition, make_entry):
    cid, entries = build(make_competition, make_entry, True, [100, 90, 80, 80])
    assert scoring.finalize(org1, cid) == (4, 4)
    assert {c["entry_id"] for c in certs(cid, "placement")} == set(entries)


def test_ranks_1_1_1_4_fourth_gets_no_placement(org1, make_competition, make_entry):
    cid, entries = build(make_competition, make_entry, True, [100, 100, 100, 50])
    assert [ranks(cid)[e] for e in entries] == [1, 1, 1, 4]
    scoring.finalize(org1, cid)
    assert {c["entry_id"] for c in certs(cid, "placement")} == set(entries[:3])
    assert len(certs(cid, "participation")) == 4


def test_absent_below_minimum_and_dnc_are_not_ranked(org1, make_competition, make_entry):
    cid = make_competition("in_progress", min_size=2, max_size=3)
    ranked = make_entry(cid, [S[1], S[2]], team_name="Ranked", score=10)
    absent = make_entry(cid, [S[3], S[4]], team_name="Absent", checked_in=False, score=20)
    small = make_entry(cid, [S[5]], team_name="Small", score=30)
    dnc = make_entry(cid, [S[6], S[7]], team_name="Dnc", score=40)
    scoring.mark_did_not_compete(org1, cid, dnc, 1)
    assert ranks(cid) == {ranked: 1}
    state = {e["entry_id"]: e for e in scoring.scoreboard(cid)}
    assert not state[absent]["is_present"] and not state[small]["is_eligible"] and state[dnc]["did_not_compete"]


def test_tied_results_list_deterministically_by_name(ctx, make_competition, make_entry):
    cid = make_competition("in_progress", min_size=1, max_size=3)
    z = make_entry(cid, [S[1]], team_name="Zeta", score=5)
    a = make_entry(cid, [S[2]], team_name="Alpha", score=5)
    rows = scoring.results(cid)
    assert [(r["entry_id"], r["entry_rank"]) for r in rows] == [(a, 1), (z, 1)]


# ---------- set_score ----------

def test_set_score_on_a_rankable_entry(org1):
    assert scoring.set_score(org1, ROBOTICS, ALPHA, " 10 ") == Decimal(10)
    row = db.query_one("SELECT value, entered_by FROM scores WHERE entry_id = %s", (ALPHA,))
    assert row == {"value": Decimal("10.00"), "entered_by": org1["id"]}


def test_score_is_stored_exactly_and_can_be_changed(org1):
    scoring.set_score(org1, ROBOTICS, ALPHA, "0.1")
    scoring.set_score(org1, ROBOTICS, ALPHA, "999999.99")
    assert db.query_one("SELECT value FROM scores WHERE entry_id = %s", (ALPHA,))["value"] == Decimal("999999.99")
    assert db.query_one("SELECT COUNT(*) AS n FROM scores WHERE entry_id = %s", (ALPHA,))["n"] == 1  # one score per entry


def test_set_score_before_the_start_is_wrong_phase(org1, make_competition, make_entry):
    cid = make_competition("check_in")
    entry = make_entry(cid, [S[2]])
    with pytest.raises(WrongPhase):
        scoring.set_score(org1, cid, entry, "5")


def test_set_score_on_an_absent_entry_is_not_rankable(org1):
    with pytest.raises(NotRankable) as e:
        scoring.set_score(org1, ROBOTICS, BETA, "5")
    assert e.value.message == "This entry is not ranked (absent, below minimum size, or marked did not compete)."


@pytest.mark.parametrize("value", ["-1", "-0.01", "1000000", "999999.991", "1.234", "abc", "", "NaN", "Infinity", "1e400", None])
def test_out_of_range_or_malformed_scores_are_refused(org1, value):
    with pytest.raises(ValidationError) as e:
        scoring.set_score(org1, ROBOTICS, ALPHA, value)
    assert e.value.message == "Score must be a number from 0 to 999999.99 with up to 2 decimals."
    assert db.query_one("SELECT COUNT(*) AS n FROM scores WHERE entry_id = %s", (ALPHA,))["n"] == 0


def test_entry_of_another_competition_is_not_found(org1):
    with pytest.raises(NotFound):
        scoring.set_score(org1, ROBOTICS, 1, "5")  # entry 1 is s1's Quiz Bowl entry
    with pytest.raises(NotFound):
        scoring.set_score(org1, ROBOTICS, 9999, "5")


def test_set_score_after_finalize_is_wrong_phase(org1):
    scoring.set_score(org1, ROBOTICS, ALPHA, "10")
    scoring.finalize(org1, ROBOTICS)
    with pytest.raises(WrongPhase):
        scoring.set_score(org1, ROBOTICS, ALPHA, "5")
    assert db.query_one("SELECT value FROM scores WHERE entry_id = %s", (ALPHA,))["value"] == Decimal("10.00")


# ---------- did not compete ----------

def test_dnc_takes_the_entry_out_and_clearing_brings_back_its_score(org1, make_competition, make_entry):
    cid, (a, b) = build(make_competition, make_entry, True, [50, 40])
    scoring.mark_did_not_compete(org1, cid, a, 1)
    assert ranks(cid) == {b: 1}
    scoring.mark_did_not_compete(org1, cid, a, 0)
    assert ranks(cid) == {a: 1, b: 2}


def test_dnc_on_an_absent_entry_is_not_rankable(org1):
    with pytest.raises(NotRankable):
        scoring.mark_did_not_compete(org1, ROBOTICS, GAMMA, 1)


def test_dnc_during_check_in_is_wrong_phase(org1, make_competition, make_entry):
    cid = make_competition("check_in")
    entry = make_entry(cid, [S[2]])
    with pytest.raises(WrongPhase):
        scoring.mark_did_not_compete(org1, cid, entry, 1)


def test_dnc_allows_finalize_without_a_score(org1, make_competition, make_entry):
    cid = make_competition("in_progress")
    entry = make_entry(cid, [S[2]])
    with pytest.raises(UnscoredEntries):
        scoring.finalize(org1, cid)
    scoring.mark_did_not_compete(org1, cid, entry, 1)
    assert scoring.finalize(org1, cid) == (1, 0)  # attended, so a participation certificate; not ranked


# ---------- the score form ----------

def test_score_form_skips_blanks_and_keeps_scores_before_a_bad_one(client, login_as, make_competition, make_entry, app):
    cid, (a, b, c) = build(make_competition, make_entry, True, [None, None, None])
    login_as("org1@eventflow.test")
    r = client.post(f"/organizer/competitions/{cid}/scores", data={f"score_{a}": "7.5", f"score_{b}": "  ", f"score_{c}": "abc"})
    assert r.headers["Location"].endswith(f"/organizer/competitions/{cid}/scores#entry-{c}")
    with app.app_context():
        saved = {row["entry_id"]: row["value"] for row in db.query("SELECT entry_id, value FROM scores WHERE entry_id IN (%s, %s, %s)", (a, b, c))}
    assert saved == {a: Decimal("7.50")}
    page = client.get(f"/organizer/competitions/{cid}/scores").get_data(as_text=True)
    row = page.split(f'id="entry-{c}"')[1].split("</tr>")[0]
    assert "Score must be a number" in row and 'value="abc"' in row and 'aria-invalid="true"' in row
    assert "Saved 1 score. The one marked below was refused" in page


def test_unchanged_score_box_does_not_overwrite_a_newer_score(client, login_as, make_competition, make_entry, app):
    cid, (a, b) = build(make_competition, make_entry, True, [10, None])
    with app.app_context():
        org1 = db.query_one("SELECT * FROM users WHERE email = 'org1@eventflow.test'")
        scoring.set_score(org1, cid, a, "12")  # another organizer saves a newer score after this page loaded
    login_as("org1@eventflow.test")
    r = client.post(f"/organizer/competitions/{cid}/scores",
                    data={f"score_{a}": "10.00", f"was_{a}": "10.00", f"score_{b}": "7", f"was_{b}": ""})
    assert r.status_code == 302
    with app.app_context():
        saved = {row["entry_id"]: row["value"] for row in db.query("SELECT entry_id, value FROM scores WHERE entry_id IN (%s, %s)", (a, b))}
    assert saved == {a: Decimal("12.00"), b: Decimal("7.00")}


def test_boxes_after_a_refused_score_keep_what_was_typed(client, login_as, make_competition, make_entry, app):
    cid, (a, b) = build(make_competition, make_entry, True, [None, None])
    login_as("org1@eventflow.test")
    client.post(f"/organizer/competitions/{cid}/scores", data={f"score_{a}": "-1", f"score_{b}": "42"})
    page = client.get(f"/organizer/competitions/{cid}/scores").get_data(as_text=True)
    assert 'value="-1"' in page.split(f'id="entry-{a}"')[1].split("</tr>")[0]
    assert 'value="42"' in page.split(f'id="entry-{b}"')[1].split("</tr>")[0]  # typed, not saved, not lost
    with app.app_context():
        assert db.query_one("SELECT COUNT(*) AS n FROM scores WHERE entry_id IN (%s, %s)", (a, b))["n"] == 0


# ---------- finalize ----------

def test_unscored_entries_block_finalize_with_the_exact_list(org1, make_competition, make_entry):
    cid = make_competition("in_progress", min_size=1, max_size=3)
    make_entry(cid, [S[2]])
    make_entry(cid, [S[3], S[4]], team_name="Nova")
    make_entry(cid, [S[5]], score=3)
    with pytest.raises(UnscoredEntries) as e:
        scoring.finalize(org1, cid)
    assert e.value.message == "These entries still need a score: Sara Two, Nova"
    assert certs(cid) == [] and db.query_one("SELECT status FROM competitions WHERE id = %s", (cid,))["status"] == "published"


def test_second_finalize_is_wrong_phase_and_adds_nothing(org1):
    scoring.set_score(org1, ROBOTICS, ALPHA, "10")
    scoring.finalize(org1, ROBOTICS)
    before = sorted(c["verification_code"] for c in certs(ROBOTICS))
    with pytest.raises(WrongPhase):
        scoring.finalize(org1, ROBOTICS)
    assert sorted(c["verification_code"] for c in certs(ROBOTICS)) == before


def test_certificate_rows_after_finalize(org1, make_competition, make_entry):
    cid = make_competition("in_progress", min_size=2, max_size=3)
    winner = make_entry(cid, [S[1], S[2]], team_name="Winner", score=10)
    db_exec("UPDATE entry_members SET checked_in_at = NULL, checked_in_by = NULL WHERE entry_id = %s AND user_id = %s",
            (winner, user_id(S[2])))  # s2 was absent from a placed team
    make_entry(cid, [S[3]], team_name="Small", score=5)
    dnc = make_entry(cid, [S[4], S[5]], team_name="Dnc", score=1)
    scoring.mark_did_not_compete(org1, cid, dnc, 1)
    scoring.finalize(org1, cid)
    by_user = {}
    for c in certs(cid):
        by_user.setdefault(c["user_id"], []).append(c["kind"])
    assert sorted(by_user[user_id(S[1])]) == ["participation", "placement"]  # placed and checked in: two rows
    assert user_id(S[2]) not in by_user                                          # absent member of a placed team: none
    assert by_user[user_id(S[3])] == ["participation"]                           # below the minimum size
    assert by_user[user_id(S[4])] == ["participation"] and by_user[user_id(S[5])] == ["participation"]  # did not compete
    codes = [c["verification_code"] for c in certs(cid)]
    assert len(codes) == len(set(codes)) and all(len(code) == 12 for code in codes)


def db_exec(sql, args):
    with db.transaction() as cur:
        cur.execute(sql, args)


def test_finalize_rolls_back_entirely_when_a_certificate_insert_fails(org1):
    scoring.set_score(org1, ROBOTICS, ALPHA, Decimal("10.00"))
    db_exec("INSERT INTO certificates (competition_id, user_id, entry_id, kind, verification_code)"
            " VALUES (%s, %s, %s, 'placement', 'ABCDEF000001')", (ROBOTICS, user_id(S[2]), ALPHA))
    with pytest.raises(FinalizeFailed):
        scoring.finalize(org1, ROBOTICS)
    assert db.query_one("SELECT status FROM competitions WHERE id = %s", (ROBOTICS,))["status"] == "published"
    assert certs(ROBOTICS, "participation") == []
    assert [(c["kind"], c["verification_code"]) for c in certs(ROBOTICS)] == [("placement", "ABCDEF000001")]


def test_after_finalize_scores_dnc_and_check_ins_are_refused(org1):
    scoring.set_score(org1, ROBOTICS, ALPHA, "10")
    scoring.finalize(org1, ROBOTICS)
    with pytest.raises(WrongPhase):
        scoring.mark_did_not_compete(org1, ROBOTICS, ALPHA, 1)
    assert checkin.scan(org1, ROBOTICS, "B5B5B5B5B5B5B5B5") == {"result": "closed"}


# ---------- access and results visibility ----------

def test_results_visibility_by_phase_and_role(client, login_as):
    login_as("s5@eventflow.test")
    assert client.get(f"/competitions/{ROBOTICS}/results").status_code == 404   # in progress: students wait
    assert client.get(f"/competitions/{POSTER}/results").status_code == 200     # finalized: everyone
    assert client.get(f"/competitions/{SPELLING}/results").status_code == 404   # draft
    client.post("/logout")
    login_as("org1@eventflow.test")
    assert client.get(f"/competitions/{QUIZ}/results").status_code == 404       # registration: nobody
    assert client.get(f"/competitions/{ROBOTICS}/results").status_code == 200   # in progress: managers (live)
    client.post("/logout")
    login_as("org2@eventflow.test")
    assert client.get(f"/competitions/{ROBOTICS}/results").status_code == 404   # not this event's manager
    assert client.get(f"/organizer/competitions/{ROBOTICS}").status_code == 404


def test_finalized_results_show_ties_and_the_students_own_state(client, login_as):
    login_as("s4@eventflow.test")  # s4 was absent from Poster Contest (F4 never checked in)
    page = client.get(f"/competitions/{POSTER}/results").get_data(as_text=True)
    assert page.count('class="ef-num ef-rank">1<') == 2 and 'class="ef-num ef-rank">3<' in page  # 90, 90, 75: 1, 1, 3
    assert "was not ranked: no member checked in." in page
    assert "F4F4F4F4F4F4F4F4" not in page and "Not ranked" not in page  # no tokens, no other entries' reasons


def test_staff_routes_require_the_events_manager(client, login_as):
    login_as("org2@eventflow.test")
    for method, path in [("get", f"/organizer/competitions/{ROBOTICS}/scores"), ("post", f"/organizer/competitions/{ROBOTICS}/scores"),
                         ("post", f"/organizer/competitions/{ROBOTICS}/dnc/{ALPHA}"), ("post", f"/organizer/competitions/{ROBOTICS}/finalize"),
                         ("get", "/organizer/competitions/9999/scores")]:
        assert getattr(client, method)(path, data={"flag": "1"} if method == "post" else None).status_code == 404, path
    client.post("/logout")
    login_as("s2@eventflow.test")
    assert client.post(f"/organizer/competitions/{ROBOTICS}/scores", data={f"score_{ALPHA}": "1"}).status_code == 403
    assert client.post(f"/organizer/competitions/{ROBOTICS}/finalize").status_code == 403


def test_score_form_entry_of_another_competition_is_404(client, login_as):
    login_as("org1@eventflow.test")
    assert client.post(f"/organizer/competitions/{ROBOTICS}/scores", data={"score_1": "5"}).status_code == 404


def test_finalize_over_http_lands_on_final_results(client, login_as, app):
    login_as("org1@eventflow.test")
    client.post(f"/organizer/competitions/{ROBOTICS}/scores", data={f"score_{ALPHA}": "10"})
    r = client.post(f"/organizer/competitions/{ROBOTICS}/finalize")
    assert r.headers["Location"].endswith(f"/competitions/{ROBOTICS}/results")
    page = client.get(r.headers["Location"]).get_data(as_text=True)
    assert "Results are final. 4 participation and 3 placement certificates were issued." in page
    again = client.post(f"/organizer/competitions/{ROBOTICS}/finalize", headers={"Referer": f"/organizer/competitions/{ROBOTICS}/scores"})
    assert "This action is not allowed at this stage of the competition." in client.get(again.headers["Location"]).get_data(as_text=True)
    with app.app_context():
        assert db.query_one("SELECT COUNT(*) AS n FROM certificates WHERE competition_id = %s", (ROBOTICS,))["n"] == 7
