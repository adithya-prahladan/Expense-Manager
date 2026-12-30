import calendar
from datetime import date

from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import extract, func

from app.budgets import bp
from app.extensions import db
from app.forms import BudgetForm
from app.models import Budget, Category, Expense
from app.utils import (
    MONTH_CHOICES,
    get_budget_spent_paise,
    get_budget_status_rows,
    paise_to_decimal,
    to_paise,
)


def _budget_category_choices(user_id):
    cats = (
        Category.query.filter_by(user_id=user_id, category_type="expense")
        .order_by(Category.name.asc())
        .all()
    )
    return [(0, "Overall Monthly Budget")] + [(c.id, c.name) for c in cats]


@bp.route("/", methods=["GET", "POST"])
@login_required
def index():
    today = date.today()
    selected_month = request.args.get("month", today.month, type=int)
    selected_year = request.args.get("year", today.year, type=int)
    if selected_month < 1 or selected_month > 12:
        selected_month = today.month

    form = BudgetForm()
    form.category_id.choices = _budget_category_choices(current_user.id)
    if request.method == "GET":
        form.month.data = selected_month
        form.year.data = selected_year

    if form.validate_on_submit():
        raw_cat_id = form.category_id.data
        cat_id = None if (raw_cat_id is None or raw_cat_id == 0) else raw_cat_id
        if cat_id is not None:
            cat = Category.query.filter_by(
                id=cat_id, user_id=current_user.id, category_type="expense"
            ).first()
            if not cat:
                flash("Invalid expense category selected.", "danger")
                return redirect(url_for("budgets.index"))

        # Explicitly check duplicates including NULL category_id (SQLite treats NULLs as distinct)
        dup_query = Budget.query.filter(
            Budget.user_id == current_user.id,
            Budget.month == form.month.data,
            Budget.year == form.year.data,
        )
        if cat_id is None:
            dup_query = dup_query.filter(Budget.category_id.is_(None))
        else:
            dup_query = dup_query.filter(Budget.category_id == cat_id)

        if dup_query.first():
            flash(
                "A budget for this category and month already exists. Edit the existing budget instead.",
                "warning",
            )
            return redirect(
                url_for("budgets.index", month=form.month.data, year=form.year.data)
            )

        b = Budget(
            user_id=current_user.id,
            category_id=cat_id,
            month=form.month.data,
            year=form.year.data,
            amount_paise=to_paise(form.amount.data),
        )
        db.session.add(b)
        db.session.commit()
        flash("Monthly budget created successfully.", "success")
        return redirect(url_for("budgets.index", month=b.month, year=b.year))

    status_rows = get_budget_status_rows(current_user.id, selected_month, selected_year)
    total_month_spent = int(
        db.session.query(func.coalesce(func.sum(Expense.amount_paise), 0))
        .filter(
            Expense.user_id == current_user.id,
            extract("year", Expense.date) == selected_year,
            extract("month", Expense.date) == selected_month,
        )
        .scalar()
        or 0
    )

    # Monthly budget history across all recorded months
    history_pairs = (
        db.session.query(Budget.year, Budget.month)
        .filter_by(user_id=current_user.id)
        .distinct()
        .order_by(Budget.year.desc(), Budget.month.desc())
        .limit(12)
        .all()
    )
    history = []
    for yr, mo in history_pairs:
        rows = get_budget_status_rows(current_user.id, mo, yr)
        overall_row = next((r for r in rows if r["is_overall"]), None)
        limit_val = (
            overall_row["limit_paise"]
            if overall_row
            else sum(r["limit_paise"] for r in rows)
        )
        spent_val = get_budget_spent_paise(current_user.id, mo, yr, None)
        pct = round((spent_val / limit_val) * 100, 1) if limit_val > 0 else 0.0
        history.append(
            {
                "year": yr,
                "month": mo,
                "label": f"{calendar.month_name[mo]} {yr}",
                "limit_paise": limit_val,
                "spent_paise": spent_val,
                "remaining_paise": limit_val - spent_val,
                "percent": pct,
                "count": len(rows),
            }
        )

    return render_template(
        "budgets/index.html",
        form=form,
        status_rows=status_rows,
        selected_month=selected_month,
        selected_year=selected_year,
        selected_month_name=calendar.month_name[selected_month],
        month_choices=MONTH_CHOICES,
        total_month_spent=total_month_spent,
        history=history,
        edit_item=None,
    )


@bp.route("/<int:budget_id>/edit", methods=["GET", "POST"])
@login_required
def edit(budget_id):
    item = Budget.query.filter_by(id=budget_id, user_id=current_user.id).first_or_404()
    form = BudgetForm()
    form.category_id.choices = _budget_category_choices(current_user.id)

    if request.method == "GET":
        form.category_id.data = item.category_id or 0
        form.month.data = item.month
        form.year.data = item.year
        form.amount.data = paise_to_decimal(item.amount_paise)

    if form.validate_on_submit():
        raw_cat_id = form.category_id.data
        cat_id = None if (raw_cat_id is None or raw_cat_id == 0) else raw_cat_id

        dup_q = Budget.query.filter(
            Budget.user_id == current_user.id,
            Budget.id != item.id,
            Budget.month == form.month.data,
            Budget.year == form.year.data,
        )
        dup_q = dup_q.filter(Budget.category_id.is_(None)) if cat_id is None else dup_q.filter(Budget.category_id == cat_id)
        if dup_q.first():
            flash("Another budget already exists for that category and month.", "warning")
            return redirect(url_for("budgets.edit", budget_id=item.id))

        item.category_id = cat_id
        item.month = form.month.data
        item.year = form.year.data
        item.amount_paise = to_paise(form.amount.data)
        db.session.commit()
        flash("Budget updated successfully.", "success")
        return redirect(url_for("budgets.index", month=item.month, year=item.year))

    status_rows = get_budget_status_rows(current_user.id, item.month, item.year)
    return render_template(
        "budgets/index.html",
        form=form,
        status_rows=status_rows,
        selected_month=item.month,
        selected_year=item.year,
        selected_month_name=calendar.month_name[item.month],
        month_choices=MONTH_CHOICES,
        total_month_spent=get_budget_spent_paise(current_user.id, item.month, item.year, None),
        history=[],
        edit_item=item,
    )


@bp.route("/<int:budget_id>/delete", methods=["POST"])
@login_required
def delete(budget_id):
    item = Budget.query.filter_by(id=budget_id, user_id=current_user.id).first_or_404()
    month, year = item.month, item.year
    db.session.delete(item)
    db.session.commit()
    flash("Budget deleted.", "success")
    return redirect(url_for("budgets.index", month=month, year=year))
