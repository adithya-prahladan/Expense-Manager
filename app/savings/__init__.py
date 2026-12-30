from flask import Blueprint

bp = Blueprint("savings", __name__, url_prefix="/savings")

from app.savings import routes  # noqa: E402, F401
