from flask import Blueprint

bp = Blueprint("income", __name__, url_prefix="/income")

from app.income import routes  # noqa: E402, F401
