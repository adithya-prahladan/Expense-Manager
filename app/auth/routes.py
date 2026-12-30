from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy import func, or_

from app.auth import bp
from app.extensions import db
from app.forms import LoginForm, RegisterForm
from app.models import User
from app.utils import seed_default_categories


@bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    form = RegisterForm()
    if form.validate_on_submit():
        username = form.username.data.strip()
        email = form.email.data.strip().lower()

        existing_user = User.query.filter(
            or_(func.lower(User.username) == username.lower(), func.lower(User.email) == email)
        ).first()
        if existing_user:
            if existing_user.email.lower() == email:
                flash("An account with this email already exists.", "danger")
            else:
                flash("This username is already taken. Please choose another.", "danger")
            return render_template("auth/register.html", form=form)

        user = User(username=username, email=email)
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()

        seed_default_categories(user)
        login_user(user)
        flash("Welcome! Your account has been created successfully.", "success")
        return redirect(url_for("main.dashboard"))

    return render_template("auth/register.html", form=form)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    form = LoginForm()
    if form.validate_on_submit():
        identifier = form.email_or_username.data.strip().lower()
        user = User.query.filter(
            or_(func.lower(User.email) == identifier, func.lower(User.username) == identifier)
        ).first()

        if user is None or not user.check_password(form.password.data):
            flash("Invalid email/username or password. Please try again.", "danger")
            return render_template("auth/login.html", form=form)

        login_user(user, remember=form.remember.data)
        flash(f"Welcome back, {user.username}!", "success")

        next_page = request.args.get("next")
        # Allow only safe relative redirects
        if next_page and next_page.startswith("/") and not next_page.startswith("//"):
            return redirect(next_page)
        return redirect(url_for("main.dashboard"))

    return render_template("auth/login.html", form=form)


@bp.route("/logout", methods=["POST", "GET"])
@login_required
def logout():
    logout_user()
    flash("You have been signed out safely.", "info")
    return redirect(url_for("auth.login"))
