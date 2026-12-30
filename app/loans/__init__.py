from flask import Blueprint

bp = Blueprint("loans", __name__, url_prefix="/loans")

from app.loans import routes  # noqa: E402, F401
