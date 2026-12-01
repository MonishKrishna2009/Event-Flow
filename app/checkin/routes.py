"""The organizer's scan page and the one endpoint that typed codes, USB scanners and the webcam all post to."""

from flask import jsonify, render_template, request

from app import when
from app.auth.decorators import current_user, role_required
from app.checkin import bp
from app.services import checkin, events


def _managed_competition(id):
    user = current_user()
    events.require_manager(user, events.event_id_for_competition(id))  # 404 for an unknown id or another event
    return user


@bp.route("/organizer/competitions/<int:id>/checkin")
@role_required("organizer", "admin")
def scan_page(id):
    user = _managed_competition(id)
    return render_template("checkin/scan.html", competition=events.visible_competition(user, id),
                           attendance=checkin.attendance(id))


@bp.route("/organizer/competitions/<int:id>/checkin", methods=["POST"])
@role_required("organizer", "admin")
def scan(id):
    user = _managed_competition(id)
    if request.is_json:
        body = request.get_json(silent=True)
        token = body.get("token") if isinstance(body, dict) else None
    else:
        token = request.form.get("token")
    result = checkin.scan(user, id, token if isinstance(token, str) else "")
    if result.get("checked_in_at"):
        result["checked_in_at"] = when(result["checked_in_at"])  # laptop-local text; jsonify would label it GMT
    return jsonify(result)
