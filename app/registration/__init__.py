from flask import Blueprint

bp = Blueprint("registration", __name__)

from app.registration import routes  # noqa: F401  (registers the routes on bp)
