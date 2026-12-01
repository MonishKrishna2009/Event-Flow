from flask import Blueprint

bp = Blueprint("certificates", __name__)

from app.certificates import routes  # noqa: F401  (registers the routes on bp)
