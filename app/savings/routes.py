from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.extensions import db
from app.forms import SavingsContributionForm, SavingsGoalForm
from app.models import SavingsContribution, SavingsGoal
from app.savings import bp
from app.utils import paise_to_decimal, to_paise


@bp.route("/", methods=["GET", "POST"])
@login_required
def index():
    form = SavingsGoalForm()
    if form.validate_on_submit():
        goal = SavingsGoal(
            user_id=current_user.id,
            name=form.name.data.strip(),
            target_amount_paise=to_paise(form.target_amount.data),
            target_date=form.target_date.data,
            description=(form.description.data or "").strip() or None,
            status=form.status.data or "active",
        )
        db.session.add(goal)
        db.session.commit()
        flash("Savings goal created successfully.", "success")
        return redirect(url_for("savings.index"))

    status_filter = request.args.get("status", "all").strip()
    query = SavingsGoal.query.filter_by(user_id=current_user.id)
    if status_filter in ("active", "completed"):
        query = query.filter_by(status=status_filter)

    goals = query.order_by(SavingsGoal.status.asc(), SavingsGoal.created_at.desc()).all()
    all_goals = SavingsGoal.query.filter_by(user_id=current_user.id).all()
    total_saved = sum(g.saved_amount_paise for g in all_goals)
    total_target = sum(g.target_amount_paise for g in all_goals)

    return render_template(
        "savings/index.html",
        form=form,
        goals=goals,
        status_filter=status_filter,
        total_saved=total_saved,
        total_target=total_target,
        active_count=sum(1 for g in all_goals if g.status == "active"),
        completed_count=sum(1 for g in all_goals if g.status == "completed"),
        edit_goal=None,
    )


@bp.route("/<int:goal_id>", methods=["GET", "POST"])
@login_required
def detail(goal_id):
    goal = SavingsGoal.query.filter_by(id=goal_id, user_id=current_user.id).first_or_404()
    contrib_form = SavingsContributionForm()

    if contrib_form.validate_on_submit():
        contrib = SavingsContribution(
            user_id=current_user.id,
            goal_id=goal.id,
            amount_paise=to_paise(contrib_form.amount.data),
            payment_method=contrib_form.payment_method.data,
            date=contrib_form.date.data,
            note=(contrib_form.note.data or "").strip() or None,
        )
        db.session.add(contrib)
        db.session.flush()

        # Auto-mark goal completed when target is reached
        if goal.saved_amount_paise >= goal.target_amount_paise and goal.status != "completed":
            goal.status = "completed"
            flash(f"Congratulations! Savings goal '{goal.name}' is now completed!", "success")
        else:
            flash("Savings contribution added (transferred from available balance).", "success")

        db.session.commit()
        return redirect(url_for("savings.detail", goal_id=goal.id))

    contributions = goal.contributions.all()
    return render_template(
        "savings/detail.html",
        goal=goal,
        contrib_form=contrib_form,
        contributions=contributions,
    )


@bp.route("/<int:goal_id>/edit", methods=["GET", "POST"])
@login_required
def edit(goal_id):
    goal = SavingsGoal.query.filter_by(id=goal_id, user_id=current_user.id).first_or_404()
    form = SavingsGoalForm(obj=goal)
    if request.method == "GET":
        form.target_amount.data = paise_to_decimal(goal.target_amount_paise)

    if form.validate_on_submit():
        goal.name = form.name.data.strip()
        goal.target_amount_paise = to_paise(form.target_amount.data)
        goal.target_date = form.target_date.data
        goal.description = (form.description.data or "").strip() or None
        goal.status = form.status.data
        db.session.commit()
        flash("Savings goal updated.", "success")
        return redirect(url_for("savings.detail", goal_id=goal.id))

    all_goals = SavingsGoal.query.filter_by(user_id=current_user.id).all()
    return render_template(
        "savings/index.html",
        form=form,
        goals=all_goals,
        status_filter="all",
        total_saved=sum(g.saved_amount_paise for g in all_goals),
        total_target=sum(g.target_amount_paise for g in all_goals),
        active_count=sum(1 for g in all_goals if g.status == "active"),
        completed_count=sum(1 for g in all_goals if g.status == "completed"),
        edit_goal=goal,
    )


@bp.route("/<int:goal_id>/complete", methods=["POST"])
@login_required
def toggle_complete(goal_id):
    goal = SavingsGoal.query.filter_by(id=goal_id, user_id=current_user.id).first_or_404()
    goal.status = "completed" if goal.status == "active" else "active"
    db.session.commit()
    flash(f"Goal marked as {goal.status}.", "success")
    return redirect(url_for("savings.detail", goal_id=goal.id))


@bp.route("/<int:goal_id>/delete", methods=["POST"])
@login_required
def delete(goal_id):
    goal = SavingsGoal.query.filter_by(id=goal_id, user_id=current_user.id).first_or_404()
    db.session.delete(goal)
    db.session.commit()
    flash("Savings goal and its contributions deleted.", "success")
    return redirect(url_for("savings.index"))


@bp.route("/contribution/<int:contribution_id>/delete", methods=["POST"])
@login_required
def delete_contribution(contribution_id):
    contrib = SavingsContribution.query.filter_by(
        id=contribution_id, user_id=current_user.id
    ).first_or_404()
    goal_id = contrib.goal_id
    db.session.delete(contrib)
    db.session.commit()
    flash("Savings contribution removed.", "success")
    return redirect(url_for("savings.detail", goal_id=goal_id))
