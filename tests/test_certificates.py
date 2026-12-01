"""M6: certificate PDFs built on demand from the rows finalize wrote, ownership, and the local /verify page.

PDF checks read back the text actually drawn on the page (tests/pdftext.py), not just the %PDF header.
"""

import datetime
import re

import pytest

from app import db
from app.pdf import build_certificate
from app.services import scoring
from app.services.errors import TooLongToPrint, UnsupportedCharacters
from tests.pdftext import pdf_sized_text, pdf_text

POSTER = 4  # finalized seed: s1 and s2 tie for 1st (90), s3 is 3rd (75), s4 absent
# Seeded certificate ids: participation s1=1, s2=2, s3=3; placement s1=4, s2=5, s3=6.
CERT = {("s1", "participation"): 1, ("s2", "participation"): 2, ("s3", "participation"): 3,
        ("s1", "placement"): 4, ("s2", "placement"): 5, ("s3", "placement"): 6}
NAMES = {"s1": "Sam One", "s2": "Sara Two", "s3": "Sean Three"}


def download(client, cert_id):
    r = client.get(f"/certificates/{cert_id}.pdf")
    return r, (pdf_text(r.data) if r.status_code == 200 else None)


def row(**over):
    base = {"kind": "participation", "name": "Sam One", "team_name": None, "competition_title": "Poster Contest",
            "event_title": "Winter Arts Day", "starts_at": datetime.datetime(2026, 11, 1, 9, 0), "verification_code": "A1B2C3D4E5F6"}
    return {**base, **over}


def words(runs):
    return " ".join(runs)


# ---------- downloads ----------

@pytest.mark.parametrize("student, kind, place", [
    ("s1", "participation", None), ("s1", "placement", "1st place"),
    ("s2", "participation", None), ("s2", "placement", "1st place"),  # tied for 1st: same place
    ("s3", "participation", None), ("s3", "placement", "3rd place"),  # 1, 1, 3: the next rank is skipped
])
def test_each_eligible_member_downloads_a_correct_pdf(app, client, login_as, student, kind, place):
    login_as(f"{student}@eventflow.test")
    with app.app_context():
        code = db.query_one("SELECT verification_code FROM certificates WHERE id = %s", (CERT[(student, kind)],))["verification_code"]
    r, (pages, runs) = download(client, CERT[(student, kind)])
    assert r.mimetype == "application/pdf" and r.data.startswith(b"%PDF")
    assert r.headers["Content-Disposition"] == f"attachment; filename=certificate-{code}.pdf"
    assert r.headers["Cache-Control"] == "no-store"
    assert pages == 1
    assert runs[0] == ("Certificate of Placement" if place else "Certificate of Participation")
    assert NAMES[student] in runs and "Poster Contest" in runs and "Winter Arts Day" in runs
    assert f"Verification code: {code}" in runs
    assert any(re.fullmatch(r"Held on \w+ \d{1,2} \w+ \d{4}", t) for t in runs)
    if place:
        assert place in runs
    else:
        assert "took part in" in runs and not any(t.endswith(" place") for t in runs)


def test_a_student_with_both_kinds_sees_both_and_an_absent_member_none(client, login_as):
    login_as("s1@eventflow.test")
    page = client.get("/me/certificates").get_data(as_text=True)
    assert 'href="/certificates/1.pdf"' in page and 'href="/certificates/4.pdf"' in page and "Placement · 1st place" in page
    client.post("/logout")
    login_as("s4@eventflow.test")  # did not check in to Poster Contest
    page = client.get("/me/certificates").get_data(as_text=True)
    assert "You have no certificates yet." in page and ".pdf" not in page


def test_team_certificates_name_the_team_and_skip_an_absent_member(app, client, login_as, make_competition, make_entry, get_user):
    cid = make_competition("in_progress", min_size=2, max_size=3)
    with app.app_context():
        first = make_entry(cid, ["s5@eventflow.test", "s6@eventflow.test"], team_name="Nova", score=30)
        make_entry(cid, ["s7@eventflow.test", "s8@eventflow.test"], team_name="Comet", score=20)
        with db.transaction() as cur:  # s6 never checked in
            cur.execute("UPDATE entry_members SET checked_in_at = NULL, checked_in_by = NULL WHERE entry_id = %s"
                        " AND user_id = (SELECT id FROM users WHERE email = 's6@eventflow.test')", (first,))
        scoring.finalize(get_user("org1@eventflow.test"), cid)
        mine = {c["kind"]: c["id"] for c in db.query("SELECT c.id, c.kind FROM certificates c JOIN users u ON u.id = c.user_id"
                                                      " WHERE c.competition_id = %s AND u.email = 's7@eventflow.test'", (cid,))}
        absent = db.query_one("SELECT COUNT(*) AS n FROM certificates c JOIN users u ON u.id = c.user_id"
                              " WHERE c.competition_id = %s AND u.email = 's6@eventflow.test'", (cid,))["n"]
    assert absent == 0
    login_as("s7@eventflow.test")
    _, (_, runs) = download(client, mine["placement"])
    assert "as a member of team Comet" in runs and "2nd place" in runs and "Stefan Seven" in runs


# ---------- ownership ----------

def test_another_students_certificate_is_404(client, login_as):
    login_as("s3@eventflow.test")
    assert client.get(f"/certificates/{CERT[('s1', 'participation')]}.pdf").status_code == 404
    assert client.get(f"/certificates/{CERT[('s1', 'placement')]}.pdf").status_code == 404
    assert client.get("/certificates/9999.pdf").status_code == 404


def test_organizer_gets_404_and_admin_may_read(client, login_as):
    login_as("org2@eventflow.test")  # even the Poster Contest organizer: not in the design's permissions
    assert client.get("/certificates/1.pdf").status_code == 404
    client.post("/logout")
    login_as("admin@eventflow.test")
    assert client.get("/certificates/1.pdf").status_code == 200


def test_logged_out_download_redirects_to_login(client):
    r = client.get("/certificates/1.pdf")
    assert r.status_code == 302 and r.headers["Location"].endswith("/login")
    assert client.get("/me/certificates").headers["Location"].endswith("/login")


# ---------- downloads only read ----------

def snapshot():
    return (
        db.query("SELECT id, user_id, entry_id, kind, verification_code, issued_at FROM certificates ORDER BY id"),
        db.query("SELECT entry_id, value, entered_by, updated_at FROM scores ORDER BY entry_id"),
        db.query("SELECT entry_id, user_id, qr_token, checked_in_at, checked_in_by FROM entry_members ORDER BY entry_id, user_id"),
        db.query("SELECT id, status, finalized_at FROM competitions ORDER BY id"),
    )


def test_repeated_downloads_change_nothing(app, client, login_as):
    with app.app_context():
        before = snapshot()
    login_as("s1@eventflow.test")
    texts = [download(client, 4)[1] for _ in range(3)]
    client.get("/me/certificates")
    client.get("/verify/D4E5F6A1B2C3")
    with app.app_context():
        assert snapshot() == before
    assert texts[0] == texts[1] == texts[2]  # same certificate every time (bytes differ only by creation date)


# ---------- PDF contents ----------

def test_unicode_names_render_as_drawn_text(ctx):
    for name in ["Łukasz Dvořák", "Zoë Ångström-Çelik", "Ἀθηνᾶ Παπαδοπούλου", "Дмитрий Иванов"]:
        pages, runs = pdf_text(build_certificate(row(name=name)))
        assert pages == 1 and name in runs


def test_characters_the_font_cannot_draw_are_refused_not_replaced(ctx):
    for name in ["李明", "مرحبا", "नमस्ते", "Sam　One"]:  # no glyphs (CJK, ideographic space), or needs shaping
        with pytest.raises(UnsupportedCharacters) as e:
            build_certificate(row(name=name))
        assert next(ch for ch in name if ch not in "Samone") in e.value.message


def test_unsupported_name_over_http_is_explained_on_my_certificates(app, client, login_as):
    with app.app_context(), db.transaction() as cur:
        cur.execute("UPDATE users SET name = 'Sam 李' WHERE email = 's1@eventflow.test'")
    login_as("s1@eventflow.test")
    r = client.get("/certificates/1.pdf", headers={"Referer": "/me/certificates"})
    assert r.status_code == 302 and r.headers["Location"].endswith("/me/certificates")
    assert "the certificate font cannot draw 李 (U+674E)" in client.get("/me/certificates").get_data(as_text=True)


def exactly(length, phrase):
    """Real-looking words, cut to exactly the validation maximum (never ending in a space)."""
    text = (phrase * 10)[:length]
    return text[:-1] + "x" if text.endswith(" ") else text


def test_longest_allowed_texts_fit_on_one_page_in_full(ctx):
    long = row(kind="placement",
               name=exactly(100, "Maximiliana Wolfeschlegelsteinhausenbergerdorff Ortega-Smythe "),
               team_name=exactly(60, "The Extraordinarily Persistent Bridge Builders "),
               competition_title=exactly(150, "International Interschool Structural Engineering and Robotics Challenge "),
               event_title=exactly(150, "Spring Science, Technology, Engineering and Mathematics Fair "))
    assert [len(long[k]) for k in ("name", "team_name", "competition_title", "event_title")] == [100, 60, 150, 150]
    pages, runs = pdf_text(build_certificate(long, 2))
    drawn = words(runs)
    assert pages == 1
    for text in (long["name"], f"as a member of team {long['team_name']}", long["competition_title"], long["event_title"]):
        assert text in drawn, text  # wrapped onto lines, nothing cut off


@pytest.mark.parametrize("name", ["Sam One", exactly(100, "Maximiliana Wolfeschlegelsteinhausenbergerdorff Ortega-Smythe ")])
def test_the_name_is_the_largest_text_on_the_page(ctx, name):
    _, sized = pdf_sized_text(build_certificate(row(kind="placement", name=name), 1))
    name_size = max(size for size, text in sized if text and text in name)
    assert all(size <= name_size for size, text in sized), sized


def test_a_name_too_wide_to_print_is_explained_not_a_500(ctx):
    with pytest.raises(TooLongToPrint):
        build_certificate(row(name="W" * 100))


def test_placement_without_a_rank_fails_loudly(ctx):
    with pytest.raises(ValueError):
        build_certificate(row(kind="placement"), None)


# ---------- /verify (no login) ----------

def test_verify_valid_code_shows_only_the_approved_fields(client):
    page = client.get("/verify/A1B2C3D4E5F6").get_data(as_text=True)
    assert "Valid" in page and "Sam One" in page and "Poster Contest" in page and "Participation" in page
    assert "@eventflow.test" not in page and "F1F1F1F1F1F1F1F1" not in page
    assert "Winter Arts Day" not in page and "Team" not in page  # only the authorised fields
    assert "Verification works only on the EventFlow laptop." in page
    placement = client.get("/verify/d4e5f6a1b2c3").get_data(as_text=True)  # case-insensitive
    assert "Placement" in placement and "1st place" in placement


@pytest.mark.parametrize("code", ["000000000000", "xyz", "A1B2C3D4E5F", "A1B2C3D4E5F6A"])
def test_verify_unknown_or_malformed_code_is_not_found(client, code):
    page = client.get(f"/verify/{code}").get_data(as_text=True)
    assert "Not found" in page and "Valid" not in page


def test_verify_form_redirects_to_the_code(client):
    r = client.get("/verify", query_string={"code": " a1b2c3d4e5f6 "})
    assert r.status_code == 302 and r.headers["Location"].endswith("/verify/a1b2c3d4e5f6")
    assert "Verification code" in client.get("/verify").get_data(as_text=True)


# ---------- navigation ----------

def test_student_nav_and_results_point_to_certificates(client, login_as):
    login_as("s1@eventflow.test")
    assert 'href="/me/certificates"' in client.get("/me/entries").get_data(as_text=True)
    assert "Your certificates for this competition are in" in client.get(f"/competitions/{POSTER}/results").get_data(as_text=True)
