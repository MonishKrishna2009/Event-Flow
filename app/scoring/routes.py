"""Organizer scoring and finalize, and the results page."""

import re

from flask import abort, flash, redirect, render_template, request, session
from werkzeug.exceptions import NotFound

from app.auth.decorators import current_user, login_required, role_required
from app.scoring import bp
from app.services import certificates, checkin, events, scoring
from app.services.errors import ServiceError


def _managed(id):
    """role_required has run; the user must manage this competition's event (404 otherwise)."""
    user = current_user()
    events.require_manager(user, events.event_id_for_competition(id))
    return user


@bp.route("/organizer/competitions/<int:id>")
@role_required("organizer", "admin")
def manage(id):
    competition = events.visible_competition(_managed(id), id)
    return render_template("scoring/manage.html", competition=competition, attendance=checkin.attendance(id),
                           board=scoring.scoreboard(id))


@bp.route("/organizer/competitions/<int:id>/scores")
@role_required("organizer", "admin")
def scores(id):
    competition = events.visible_competition(_managed(id), id)
    board = scoring.scoreboard(id)
    return render_template("scoring/scores.html", competition=competition, board=board,
                           preview=scoring.finalize_preview(board), score_error=session.pop("score_error", None),
                           drafts=session.pop("score_drafts", {}))


@bp.route("/organizer/competitions/<int:id>/scores", methods=["POST"])
@role_required("organizer", "admin")
def save_scores(id):
    user = _managed(id)
    # Only boxes the organizer changed: an unchanged box would write back the score shown when the page loaded,
    # over a newer one another organizer saved since.
    fields = sorted(
        (int(m.group(1)), value) for key, value in request.form.items()
        if (m := re.fullmatch(r"score_(\d+)", key)) and value.strip()
        and value.strip() != request.form.get(f"was_{m.group(1)}", "").strip()
    )
    saved = 0
    for i, (entry_id, value) in enumerate(fields):  # ascending entry id; each score in its own transaction
        try:
            scoring.set_score(user, id, entry_id, value)
        except ServiceError as e:
            # Scores before it (by entry id) stay saved. The refused one is shown beside its entry, and every later
            # changed box keeps what was typed (not saved yet), so nothing typed is lost.
            session["score_error"] = {"entry_id": entry_id, "message": e.message, "value": value}
            session["score_drafts"] = {str(eid): v for eid, v in fields[i + 1:]}
            done = f"Saved {saved} score{'' if saved == 1 else 's'}. " if saved else ""
            flash(done + "The one marked below was refused; the other changed boxes keep what you typed and are not saved yet.",
                  "info")
            return redirect(f"/organizer/competitions/{id}/scores#entry-{entry_id}")
        saved += 1
    flash(f"Saved {saved} score{'' if saved == 1 else 's'}." if saved else "No scores changed.", "success" if saved else "info")
    return redirect(f"/organizer/competitions/{id}/scores")


@bp.route("/organizer/competitions/<int:id>/dnc/<int:entry_id>", methods=["POST"])
@role_required("organizer", "admin")
def did_not_compete(id, entry_id):
    user = _managed(id)
    flag = request.form.get("flag")
    scoring.mark_did_not_compete(user, id, entry_id, 1 if flag == "1" else 0 if flag == "0" else None)
    flash("Marked as did not compete." if flag == "1" else "Did not compete cleared.", "success")
    return redirect(f"/organizer/competitions/{id}/scores#entry-{entry_id}")


@bp.route("/organizer/competitions/<int:id>/finalize", methods=["POST"])
@role_required("organizer", "admin")
def finalize(id):
    user = _managed(id)
    participation, placement = scoring.finalize(user, id)
    flash(f"Results are final. {participation} participation and {placement} placement certificates were issued.", "success")
    return redirect(f"/competitions/{id}/results")


@bp.route("/competitions/<int:id>/results")
@login_required
def results(id):
    user = current_user()
    competition = events.visible_competition(user, id)  # 404 for students on a draft
    manager = user["role"] != "student"
    if manager:
        try:
            events.require_manager(user, competition["event_id"])
        except NotFound:  # an unassigned organizer is treated like everyone else
            manager = False
    if competition["phase"] == "finalized" or (competition["phase"] == "in_progress" and manager):
        board = scoring.scoreboard(id) if manager else None
        return render_template("scoring/results.html", competition=competition, ranked=scoring.results(id),
                               manager=manager, board=board, mine=scoring.my_entry(user, id),
                               has_certificates=any(c["competition_id"] == id for c in certificates.for_user(user)))
    abort(404)
