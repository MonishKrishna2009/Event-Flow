"""Discovery for every logged-in user, and the organizer's competition list."""

from flask import render_template, session

from app.auth.decorators import current_user, login_required, role_required
from app.events import bp
from app.services import events


@bp.route("/")
@login_required
def upcoming():
    return render_template("events/list.html", events=events.upcoming_events())


@bp.route("/events/past")
@login_required
def past():
    return render_template("events/past.html", events=events.past_events())


@bp.route("/events/<int:event_id>")
@login_required
def detail(event_id):
    event, competitions = events.event_detail(current_user(), event_id)
    return render_template("events/detail.html", event=event, competitions=competitions,
                           reg_error=session.pop("reg_error", None))


@bp.route("/organizer")
@role_required("organizer", "admin")
def organizer():
    return render_template("events/organizer_list.html", competitions=events.organizer_competitions(current_user()))
