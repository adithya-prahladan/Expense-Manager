import calendar
from datetime import date, datetime

from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import extract, func, or_

from app.expenses import bp
from app.extensions import db
from app.forms import ExpenseForm
from app.models import Category, Expense
from app.utils import PAYMENT_METHODS, paise_to_decimal, to_paise


def _expense_category_choices(user_id):
    cats = (
        Category.query.filter_by(user_id=user_id, category_type="expense")
        .order_by(Category.name.asc())
        .all()
    )
    return [(c.id, c.name) for c in cats]


def _monthly_expense_history(user_id, limit=6):
    rows = (
        db.session.query(
            extract("year", Expense.date).label("yr"),
            extract("month", Expense.date).label("mo"),
            func.coalesce(func.sum(Expense.amount_paise), 0).label("total"),
            func.count(Expense.id).label("cnt"),
        )
        .filter(Expense.user_id == user_id)
        .group_by("yr", "mo")
        .order_by(db.desc("yr"), db.desc("mo"))
        .limit(limit)
        .all()
    )
    return [
        {
            "year": int(r.yr),
            "month": int(r.mo),
            "label": f"{calendar.month_name[int(r.mo)]} {int(r.yr)}",
            "total_paise": int(r.total or 0),
            "count": int(r.cnt or 0),
        }
        for r in rows
    ]


@bp.route("/", methods=["GET", "POST"])
@login_required
def index():
    form = ExpenseForm()
    form.category_id.choices = _expense_category_choices(current_user.id)

    if form.validate_on_submit():
        cat = Category.query.filter_by(
            id=form.category_id.data,
            user_id=current_user.id,
            category_type="expense",
        ).first()
        if not cat:
            flash("Invalid expense category selected.", "danger")
            return redirect(url_for("expenses.index"))

        exp = Expense(
            user_id=current_user.id,
            category_id=cat.id,
            title=form.title.data.strip(),
            amount_paise=to_paise(form.amount.data),
            payment_method=form.payment_method.data,
            date=form.date.data,
            description=(form.description.data or "").strip() or None,
        )
        db.session.add(exp)
        db.session.commit()
        flash("Expense recorded successfully.", "success")
        return redirect(url_for("expenses.index"))

    # Filters
    search = request.args.get("q", "").strip()
    category_id = request.args.get("category_id", type=int)
    payment_method = request.args.get("payment_method", "").strip()
    date_str = request.args.get("date", "").strip()

    query = Expense.query.filter_by(user_id=current_user.id)
    if search:
        like_q = f"%{search}%"
        query = query.filter(
            or_(Expense.title.ilike(like_q), Expense.description.ilike(like_q))
        )
    if category_id:
        query = query.filter(Expense.category_id == category_id)
    if payment_method:
        query = query.filter(Expense.payment_method == payment_method)
    if date_str:
        try:
            d = datetime.strptime(date_str, "%Y-%m-%d").date()
            query = query.filter(Expense.date == d)
        except ValueError:
            pass

    total_filtered_paise = int(
        query.with_entities(func.coalesce(func.sum(Expense.amount_paise), 0)).scalar()
        or 0
    )

    page = request.args.get("page", 1, type=int)
    pagination = query.order_by(Expense.date.desc(), Expense.id.desc()).paginate(
        page=page, per_page=15, error_out=False
    )

    categories = (
        Category.query.filter_by(user_id=current_user.id, category_type="expense")
        .order_by(Category.name.asc())
        .all()
    )

    today = date.today()
    month_total_paise = int(
        db.session.query(func.coalesce(func.sum(Expense.amount_paise), 0))
        .filter(
            Expense.user_id == current_user.id,
            extract("year", Expense.date) == today.year,
            extract("month", Expense.date) == today.month,
        )
        .scalar()
        or 0
    )

    return render_template(
        "expenses/index.html",
        form=form,
        items=pagination.items,
        pagination=pagination,
        categories=categories,
        payment_methods=PAYMENT_METHODS,
        total_filtered_paise=total_filtered_paise,
        month_total_paise=month_total_paise,
        monthly_history=_monthly_expense_history(current_user.id),
        filters={
            "q": search,
            "category_id": category_id,
            "payment_method": payment_method,
            "date": date_str,
        },
        edit_item=None,
    )


@bp.route("/<int:expense_id>/edit", methods=["GET", "POST"])
@login_required
def edit(expense_id):
    item = Expense.query.filter_by(id=expense_id, user_id=current_user.id).first_or_404()
    if item.loan_payment_id is not None:
        flash(
            "This interest expense is auto-linked to a loan repayment. Please edit it from the Loan page.",
            "info",
        )
        return redirect(url_for("loans.index"))

    form = ExpenseForm(obj=item)
    form.category_id.choices = _expense_category_choices(current_user.id)
    if request.method == "GET":
        form.amount.data = paise_to_decimal(item.amount_paise)

    if form.validate_on_submit():
        cat = Category.query.filter_by(
            id=form.category_id.data,
            user_id=current_user.id,
            category_type="expense",
        ).first()
        if not cat:
            flash("Invalid expense category.", "danger")
            return redirect(url_for("expenses.edit", expense_id=item.id))

        item.title = form.title.data.strip()
        item.amount_paise = to_paise(form.amount.data)
        item.category_id = cat.id
        item.payment_method = form.payment_method.data
        item.date = form.date.data
        item.description = (form.description.data or "").strip() or None
        db.session.commit()
        flash("Expense updated successfully.", "success")
        return redirect(url_for("expenses.index"))

    categories = (
        Category.query.filter_by(user_id=current_user.id, category_type="expense")
        .order_by(Category.name.asc())
        .all()
    )
    items = (
        Expense.query.filter_by(user_id=current_user.id)
        .order_by(Expense.date.desc(), Expense.id.desc())
        .limit(15)
        .all()
    )
    return render_template(
        "expenses/index.html",
        form=form,
        items=items,
        pagination=None,
        categories=categories,
        payment_methods=PAYMENT_METHODS,
        total_filtered_paise=sum(i.amount_paise for i in items),
        month_total_paise=0,
        monthly_history=_monthly_expense_history(current_user.id),
        filters={"q": "", "category_id": None, "payment_method": "", "date": ""},
        edit_item=item,
    )


@bp.route("/<int:expense_id>/delete", methods=["POST"])
@login_required
def delete(expense_id):
    item = Expense.query.filter_by(id=expense_id, user_id=current_user.id).first_or_404()
    if item.loan_payment_id is not None:
        flash(
            "This interest expense is auto-linked to a loan repayment. Delete the repayment from the Loan page.",
            "warning",
        )
        return redirect(url_for("loans.index"))

    db.session.delete(item)
    db.session.commit()
    flash("Expense record deleted.", "success")
    return redirect(url_for("expenses.index"))
