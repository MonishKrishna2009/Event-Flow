"""Admin: events, competitions, publishing, organizers and users. Every route is admin-only."""

from flask import abort, flash, redirect, render_template, request

from app.admin import bp
from app.auth.decorators import current_user, role_required
from app.services import accounts, events
from app.services.errors import ServiceError, ValidationError

EVENTS = "/admin/events"


@bp.before_request
@role_required("admin")
def _admins_only():
    return None


def _form_values(names):
    return {name: request.form.get(name, "") for name in names}


# ---------- overview ----------

@bp.route("/events")
def event_list():
    return render_template("admin/events.html", events=events.admin_events(), organizers=events.organizers())


# ---------- events ----------

EVENT_FIELDS = ("title", "description", "venue", "starts_at", "ends_at")


@bp.route("/events/new", methods=["GET", "POST"])
def event_new():
    form, error = {}, None
    if request.method == "POST":
        form = _form_values(EVENT_FIELDS)
        try:
            events.create_event(current_user(), request.form)
        except ServiceError as e:
            error = e
            flash(e.message, "error")
        else:
            flash(f"Event “{form['title'].strip()}” created as a draft.", "success")
            return redirect(EVENTS)
    return render_template("admin/event_form.html", event=None, form=form, error=error), (422 if error else 200)


@bp.route("/events/<int:event_id>/edit", methods=["GET", "POST"])
def event_edit(event_id):
    event = events.get_event(event_id)
    form, error = _event_form(event), None
    if request.method == "POST":
        form = _form_values(EVENT_FIELDS)
        try:
            events.update_event(current_user(), event_id, request.form)
        except ServiceError as e:
            error = e
            flash(e.message, "error")
        else:
            flash("Event saved.", "success")
            return redirect(EVENTS)
    return render_template("admin/event_form.html", event=event, form=form, error=error), (422 if error else 200)


def _event_form(event):
    return {
        "title": event["title"], "description": event["description"] or "", "venue": event["venue"],
        "starts_at": event["starts_at"].strftime("%Y-%m-%dT%H:%M"),
        "ends_at": event["ends_at"].strftime("%Y-%m-%dT%H:%M"),
    }


@bp.route("/events/<int:event_id>/publish", methods=["POST"])
def event_publish(event_id):
    try:
        events.publish_event(current_user(), event_id)
    except ServiceError as e:
        flash(e.message, "error")
    else:
        flash("Event published. Students can now see it.", "success")
    return redirect(EVENTS)


@bp.route("/events/<int:event_id>/organizers", methods=["POST"])
def event_organizers(event_id):
    action = request.form.get("action")
    try:
        user_id = int(request.form.get("user_id", ""))
    except ValueError:
        user_id = None
    try:
        if user_id is None:
            raise ValidationError("Choose an organizer account.", "user_id")
        if action == "assign":
            events.assign_organizer(current_user(), event_id, user_id)
            flash("Organizer assigned.", "success")
        elif action == "unassign":
            events.unassign_organizer(current_user(), event_id, user_id)
            flash("Organizer removed from this event.", "success")
        else:
            abort(400)
    except ServiceError as e:
        flash(e.message, "error")
    return redirect(EVENTS)


# ---------- competitions ----------

COMPETITION_FIELDS = ("title", "description", "venue", "registration_closes_at", "starts_at", "ends_at",
                      "min_size", "max_size", "higher_wins")


@bp.route("/events/<int:event_id>/competitions/new", methods=["GET", "POST"])
def competition_new(event_id):
    event = events.get_event(event_id)
    form, error = {"min_size": "1", "max_size": "1", "higher_wins": "1"}, None
    if request.method == "POST":
        form = _form_values(COMPETITION_FIELDS)
        try:
            events.create_competition(current_user(), event_id, request.form)
        except ServiceError as e:
            error = e
            flash(e.message, "error")
        else:
            flash(f"Competition “{form['title'].strip()}” created as a draft.", "success")
            return redirect(EVENTS)
    return render_template("admin/competition_form.html", event=event, competition=None, form=form,
                           locked=set(), error=error), (422 if error else 200)


@bp.route("/competitions/<int:competition_id>/edit", methods=["GET", "POST"])
def competition_edit(competition_id):
    competition = events.visible_competition(current_user(), competition_id)
    event = events.get_event(competition["event_id"])
    form, error = _competition_form(competition), None
    if request.method == "POST":
        form = {**form, **{k: v for k, v in _form_values(COMPETITION_FIELDS).items() if k in request.form}}
        try:
            events.update_competition(current_user(), competition_id, request.form)
        except ServiceError as e:
            error = e
            flash(e.message, "error")
        else:
            flash("Competition saved.", "success")
            return redirect(EVENTS)
    return render_template("admin/competition_form.html", event=event, competition=competition, form=form,
                           locked=events.locked_times(competition), error=error), (422 if error else 200)


def _competition_form(c):
    form = {name: c[name] for name in ("title", "venue")}
    form["description"] = c["description"] or ""
    for name in events.TIME_FIELDS:
        form[name] = c[name].strftime("%Y-%m-%dT%H:%M")
    form.update(min_size=str(c["min_size"]), max_size=str(c["max_size"]), higher_wins=str(c["higher_wins"]))
    return form


@bp.route("/competitions/<int:competition_id>/publish", methods=["POST"])
def competition_publish(competition_id):
    try:
        events.publish_competition(current_user(), competition_id)
    except ServiceError as e:
        flash(e.message, "error")
    else:
        flash("Competition published. Registration is open.", "success")
    return redirect(EVENTS)


@bp.route("/competitions/<int:competition_id>/close-registration", methods=["POST"])
def competition_close_registration(competition_id):
    try:
        events.close_registration_now(current_user(), competition_id)
    except ServiceError as e:
        flash(e.message, "error")
    else:
        flash("Registration closed. The competition is now in check-in.", "success")
    return redirect(EVENTS)


# ---------- users ----------

@bp.route("/users")
def users():
    return render_template("admin/users.html", users=accounts.list_users())


@bp.route("/users/<int:user_id>/active", methods=["POST"])
def user_active(user_id):
    active = request.form.get("active") == "1"
    if user_id == current_user()["id"] and not active:
        flash("You cannot deactivate your own account.", "error")
        return redirect("/admin/users")
    if not accounts.set_active(user_id, active):
        abort(404)
    flash("Account activated." if active else "Account deactivated. That user is logged out on their next request.",
          "success")
    return redirect("/admin/users")
