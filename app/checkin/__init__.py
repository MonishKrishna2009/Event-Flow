from flask import Blueprint

bp = Blueprint("checkin", __name__)

from app.checkin import routes  # noqa: F401  (registers the routes on bp)
