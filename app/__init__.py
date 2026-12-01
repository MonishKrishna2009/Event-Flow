"""EventFlow application factory."""

import posixpath

import pymysql
from flask import Flask, abort, flash, jsonify, redirect, render_template, request
from flask_wtf.csrf import CSRFError, CSRFProtect

from app import cli, db
from app.pdf import PLACES
from app.services.errors import ServiceError
from config import DEFAULT_SECRET_KEY, Config

csrf = CSRFProtect()

DB_DOWN_ERRNOS = (2003, 2006, 2013)
STATIC_FOLDERS = ("css", "fonts", "js", "vendor")


def wants_json():
    return request.accept_mimetypes.best == "application/json"


def when(dt):
    """Tue 9 Dec 2026, 23:59 (laptop local time, as stored)."""
    return f"{dt:%a} {dt.day} {dt:%b %Y}, {dt:%H:%M}" if dt else ""


def until(then, now):
    """How long until `then`, in words: "in 6 days", "in 5 hours", "in 12 minutes", "in under a minute".

    `now` is the database's own NOW() read with the row, the same clock that decides the competition phase,
    so this never disagrees with whether registration is open. At or after `then` it says "closed".
    """
    seconds = (then - now).total_seconds()
    if seconds <= 0:
        return "closed"
    if seconds < 60:
        return "in under a minute"
    for size, unit in ((86400, "day"), (3600, "hour"), (60, "minute")):
        if seconds >= size:
            n = int(seconds // size)
            return f"in {n} {unit}{'' if n == 1 else 's'}"


def day_range(start, end):
    """Tue 2 Dec – Sun 14 Dec 2025, or Tue 2 Dec 2025 when both are the same day."""
    if start.date() == end.date():
        return f"{start:%a} {start.day} {start:%b %Y}"
    return f"{start:%a} {start.day} {start:%b} – {end:%a} {end.day} {end:%b %Y}"


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    if app.config["SECRET_KEY"] == DEFAULT_SECRET_KEY and not app.config.get("TESTING"):
        raise RuntimeError("SECRET_KEY is not set: copy .env.example to .env and set a long random SECRET_KEY.")

    csrf.init_app(app)
    cli.register(app)
    app.teardown_appcontext(db.close_db)
    _register_error_handlers(app)

    from app.admin import bp as admin_bp
    from app.auth import bp as auth_bp
    from app.auth.decorators import current_user
    from app.certificates import bp as certificates_bp
    from app.checkin import bp as checkin_bp
    from app.events import bp as events_bp
    from app.registration import bp as registration_bp
    from app.scoring import bp as scoring_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(events_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(registration_bp)
    app.register_blueprint(checkin_bp)
    app.register_blueprint(scoring_bp)
    app.register_blueprint(certificates_bp)
    app.add_template_filter(when)
    app.add_template_global(day_range)
    app.add_template_global(until)
    app.add_template_global(PLACES, "PLACES")  # one wording for the PDF, My certificates and /verify

    def template_user():
        # Error pages render through base.html; a database outage must not turn them into a 500.
        try:
            return current_user()
        except pymysql.err.OperationalError as e:
            if e.args and e.args[0] in DB_DOWN_ERRNOS:
                return None
            raise

    @app.before_request
    def serve_built_assets_only():
        # Only the built asset folders are served; the Tailwind source and any working files never are.
        # Lower-cased and normalized first: Windows paths ignore case, and "css/../src" must not slip through.
        path = posixpath.normpath(request.path.lower())
        if path.startswith("/static/") and path.split("/")[2] not in STATIC_FOLDERS:
            abort(404)

    # A function, not a value: pages like db_down.html must render without a query.
    app.context_processor(lambda: {"current_user": template_user})
    return app


def _register_error_handlers(app):
    @app.errorhandler(ServiceError)
    def service_error(e):
        if wants_json():
            return jsonify(error=e.message), 409
        flash(e.message, "error")
        return redirect(request.referrer or "/")

    @app.errorhandler(403)
    def forbidden(e):
        if wants_json():
            return jsonify(error="Forbidden"), 403
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(e):
        if wants_json():
            return jsonify(error="Not found"), 404
        return render_template("errors/404.html"), 404

    @app.errorhandler(CSRFError)
    def csrf_error(e):
        if wants_json():
            return jsonify(error="Session expired; reload the page"), 400
        return render_template("errors/400.html"), 400

    @app.errorhandler(pymysql.err.OperationalError)
    def db_error(e):
        if e.args and e.args[0] in DB_DOWN_ERRNOS:
            db.close_db(None)
            if wants_json():
                return jsonify(error="Database unavailable"), 503
            return render_template("errors/db_down.html"), 503
        raise e
