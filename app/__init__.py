import calendar
from datetime import date

from flask import Flask, render_template, request
from flask_login import current_user
from sqlalchemy import event
from sqlalchemy.engine import Engine

from config import Config
from app.extensions import csrf, db, login_manager, migrate


@event.listens_for(Engine, "connect")
def _set_sqlite_pragma(dbapi_connection, connection_record):
    """Enable foreign key constraints on SQLite connections."""
    try:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()
    except Exception:
        pass


def create_app(config_class=Config):
    """Application factory creating and configuring the Flask app."""
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Initialize Flask extensions
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)

    # Ensure models are imported so Alembic/Flask-Migrate detects all tables
    from app import models  # noqa: F401
    from app.models import Notification
    from app.utils import (
        format_indian_number,
        format_inr,
        paise_to_decimal,
        sync_notifications_for_user,
    )

    # Register blueprints
    from app.auth import bp as auth_bp
    from app.main import bp as main_bp
    from app.income import bp as income_bp
    from app.expenses import bp as expenses_bp
    from app.transactions import bp as transactions_bp
    from app.budgets import bp as budgets_bp
    from app.savings import bp as savings_bp
    from app.chitty import bp as chitty_bp
    from app.loans import bp as loans_bp
    from app.reports import bp as reports_bp
    from app.notifications import bp as notifications_bp
    from app.categories import bp as categories_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(income_bp)
    app.register_blueprint(expenses_bp)
    app.register_blueprint(transactions_bp)
    app.register_blueprint(budgets_bp)
    app.register_blueprint(savings_bp)
    app.register_blueprint(chitty_bp)
    app.register_blueprint(loans_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(notifications_bp)
    app.register_blueprint(categories_bp)

    # Jinja2 filters for clean currency and date display
    @app.template_filter("inr")
    def inr_filter(amount_paise, symbol=None):
        sym = symbol or (
            current_user.currency_symbol if current_user.is_authenticated else "₹"
        )
        return format_inr(amount_paise, sym)

    @app.template_filter("ind_num")
    def ind_num_filter(amount_paise):
        return format_indian_number(amount_paise)

    @app.template_filter("rupees_dec")
    def rupees_dec_filter(amount_paise):
        return f"{paise_to_decimal(amount_paise):.2f}"

    @app.template_filter("month_name")
    def month_name_filter(month_num):
        try:
            return calendar.month_name[int(month_num)]
        except (ValueError, IndexError):
            return ""

    # Inject navigation notifications and user defaults into every template
    @app.context_processor
    def inject_globals():
        ctx = {
            "today_date": date.today(),
            "current_year": date.today().year,
            "unread_notifications_count": 0,
            "nav_notifications": [],
            "currency_symbol": "₹",
        }
        if current_user.is_authenticated:
            ctx["currency_symbol"] = current_user.currency_symbol or "₹"
            if request.method == "GET" and not (
                request.endpoint and request.endpoint.startswith("static")
            ):
                try:
                    sync_notifications_for_user(current_user)
                except Exception:
                    db.session.rollback()
            unread_q = Notification.query.filter_by(
                user_id=current_user.id, is_read=False
            )
            ctx["unread_notifications_count"] = unread_q.count()
            ctx["nav_notifications"] = (
                Notification.query.filter_by(user_id=current_user.id)
                .order_by(Notification.is_read.asc(), Notification.created_at.desc())
                .limit(6)
                .all()
            )
        return ctx

    # Custom error pages
    @app.errorhandler(404)
    def not_found_error(error):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()
        return render_template("errors/500.html"), 500

    return app
