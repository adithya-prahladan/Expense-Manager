from flask import Blueprint

bp = Blueprint("chitty", __name__, url_prefix="/chitty")

from app.chitty import routes  # noqa: E402, F401
