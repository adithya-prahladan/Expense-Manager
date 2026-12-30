from datetime import date

from flask import flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import func

from app.extensions import db
from app.forms import ChangePasswordForm, ProfileForm, SettingsForm
from app.main import bp
from app.models import User
from app.utils import (
    build_expense_category_breakdown,
    build_monthly_series,
    calculate_user_summary,
    collect_unified_transactions,
    get_budget_status_rows,
    get_upcoming_and_overdue_items,
)


@bp.route("/")
def landing():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    return render_template("main/landing.html")


@bp.route("/dashboard")
@login_required
def dashboard():
    today = date.today()
    summary = calculate_user_summary(current_user.id, ref_date=today)
    budget_rows = get_budget_status_rows(current_user.id, today.month, today.year)
    upcoming, overdue = get_upcoming_and_overdue_items(
        current_user.id, reminder_days=current_user.reminder_days or 7
    )
    recent_transactions = collect_unified_transactions(current_user.id)[:8]

    # Chart.js data
    monthly_series = build_monthly_series(current_user.id, months_back=6, ref_date=today)
    month_start = date(today.year, today.month, 1)
    category_breakdown = build_expense_category_breakdown(
        current_user.id, start_date=month_start, end_date=today
    )

    return render_template(
        "main/dashboard.html",
        summary=summary,
        budget_rows=budget_rows,
        upcoming_items=upcoming[:6],
        overdue_items=overdue[:6],
        recent_transactions=recent_transactions,
        monthly_series=monthly_series,
        category_breakdown=category_breakdown,
        today=today,
    )


@bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    form = ProfileForm(obj=current_user)
    if form.validate_on_submit():
        new_username = form.username.data.strip()
        new_email = form.email.data.strip().lower()

        dup_username = User.query.filter(
            User.id != current_user.id,
            func.lower(User.username) == new_username.lower(),
        ).first()
        if dup_username:
            flash("That username is already taken by another account.", "danger")
            return render_template("main/profile.html", form=form)

        dup_email = User.query.filter(
            User.id != current_user.id,
            func.lower(User.email) == new_email,
        ).first()
        if dup_email:
            flash("That email address is already registered to another account.", "danger")
            return render_template("main/profile.html", form=form)

        current_user.username = new_username
        current_user.email = new_email
        db.session.commit()
        flash("Profile updated successfully.", "success")
        return redirect(url_for("main.profile"))

    summary = calculate_user_summary(current_user.id)
    return render_template("main/profile.html", form=form, summary=summary)


@bp.route("/change-password", methods=["GET", "POST"])
@login_required
def change_password():
    form = ChangePasswordForm()
    if form.validate_on_submit():
        if not current_user.check_password(form.current_password.data):
            flash("Current password is incorrect.", "danger")
            return render_template("main/change_password.html", form=form)
        if form.current_password.data == form.new_password.data:
            flash("New password must be different from your current password.", "warning")
            return render_template("main/change_password.html", form=form)
        current_user.set_password(form.new_password.data)
        db.session.commit()
        flash("Password changed successfully.", "success")
        return redirect(url_for("main.profile"))

    return render_template("main/change_password.html", form=form)


@bp.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    form = SettingsForm(obj=current_user)
    if form.validate_on_submit():
        current_user.theme_preference = form.theme_preference.data
        current_user.reminder_days = form.reminder_days.data
        current_user.currency_symbol = form.currency_symbol.data
        db.session.commit()
        flash("Preferences saved.", "success")
        return redirect(url_for("main.settings"))

    return render_template("main/settings.html", form=form)


@bp.route("/settings/theme", methods=["POST"])
@login_required
def save_theme():
    data = request.get_json(silent=True) or {}
    theme = data.get("theme", "light")
    if theme in ("light", "dark"):
        current_user.theme_preference = theme
        db.session.commit()
        return jsonify({"ok": True, "theme": theme})
    return jsonify({"ok": False}), 400
