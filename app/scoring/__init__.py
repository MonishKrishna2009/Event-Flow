from flask import Blueprint

bp = Blueprint("scoring", __name__)

from app.scoring import routes  # noqa: F401  (registers the routes on bp)
