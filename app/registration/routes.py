"""Student registration: register alone, create or join a team, leave, My entries and the member's QR image."""

import re
from io import BytesIO
from urllib.parse import urlsplit

import qrcode
from flask import abort, flash, redirect, render_template, request, send_file, session

from app import db
from app.auth.decorators import current_user, role_required
from app.registration import bp
from app.services import registration
from app.services.errors import InvalidJoinCode, ServiceError, TeamNameTaken


def _back_to_section(e, form, value=None):
    """Show a refusal inside the competition section the form came from, keeping the typed value.

    The posted section id only decides where the alert is drawn; every rule was already checked by the service.
    """
    section = request.form.get("section", type=int)
    page = (request.referrer or "/").split("#")[0]
    # Only an event page shows (and clears) reg_error. Anything else, including a missing Referer, gets a flash.
    if section is None or not re.fullmatch(r"/events/\d+", urlsplit(page).path):
        flash(e.message, "error")
        return redirect(page)
    invalid = e.field is not None or isinstance(e, (TeamNameTaken, InvalidJoinCode))  # the typed value is the problem
    session["reg_error"] = {"section": section, "form": form, "message": e.message, "invalid": invalid, "value": value}
    return redirect(f"{page}#c-{section}-registration")


def _landed(entry_id, message):
    flash(message, "success")
    # The alert sits above the list; a fragment would scroll it away, so mark the row with ?new= instead.
    return redirect(f"/me/entries?new={entry_id}")


def _entry_names(entry_id):
    return db.query_one(
        "SELECT e.team_name, c.title FROM entries e JOIN competitions c ON c.id = e.competition_id WHERE e.id = %s",
        (entry_id,),
    )


@bp.route("/competitions/<int:id>/register", methods=["POST"])
@role_required("student")
def register(id):
    try:
        entry_id = registration.register_individual(current_user(), id)
    except ServiceError as e:
        return _back_to_section(e, "alone")
    title = _entry_names(entry_id)["title"]
    return _landed(entry_id, f"You're registered for {title}. Your entry and its code are in the highlighted row.")


@bp.route("/competitions/<int:id>/teams", methods=["POST"])
@role_required("student")
def create_team(id):
    name = request.form.get("team_name", "")
    try:
        entry_id, code = registration.create_team(current_user(), id, name)
    except ServiceError as e:
        return _back_to_section(e, "create", name)
    n = _entry_names(entry_id)
    return _landed(entry_id, f"You created team {n['team_name']} in {n['title']}. Share join code {code} with your teammates.")


@bp.route("/teams/join", methods=["POST"])
@role_required("student")
def join_team():
    code = request.form.get("join_code", "")
    try:
        entry_id = registration.join_team(current_user(), code)
    except ServiceError as e:
        return _back_to_section(e, "join", code)
    n = _entry_names(entry_id)  # the code decides the competition, which may not be the section it was typed in
    return _landed(entry_id, f"You joined team {n['team_name']} in {n['title']}.")


@bp.route("/entries/<int:id>/leave", methods=["POST"])
@role_required("student")
def leave(id):
    title, team = registration.leave(current_user(), id)
    flash(f"You left team {team} in {title}." if team else f"You have withdrawn from {title}.", "success")
    return redirect("/me/entries")


@bp.route("/me/entries")
@role_required("student")
def my_entries():
    return render_template("registration/my_entries.html", entries=registration.my_entries(current_user()),
                           new_id=request.args.get("new", type=int))


@bp.route("/me/qr/<token>.png")
@role_required("student")
def qr(token):
    if not registration.owns_token(current_user(), token):
        abort(404)
    buf = BytesIO()
    qrcode.make(token).save(buf)
    buf.seek(0)
    return send_file(buf, mimetype="image/png")
