from datetime import date, datetime

from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import extract, func, or_

from app.extensions import db
from app.forms import IncomeForm
from app.income import bp
from app.models import Category, Income
from app.utils import MONTH_CHOICES, PAYMENT_METHODS, paise_to_decimal, to_paise


def _income_category_choices(user_id):
    cats = (
        Category.query.filter_by(user_id=user_id, category_type="income")
        .order_by(Category.name.asc())
        .all()
    )
    return [(c.id, c.name) for c in cats]


@bp.route("/", methods=["GET", "POST"])
@login_required
def index():
    form = IncomeForm()
    form.category_id.choices = _income_category_choices(current_user.id)

    if form.validate_on_submit():
        cat = Category.query.filter_by(
            id=form.category_id.data,
            user_id=current_user.id,
            category_type="income",
        ).first()
        if not cat:
            flash("Invalid income category selected.", "danger")
            return redirect(url_for("income.index"))

        income_item = Income(
            user_id=current_user.id,
            category_id=cat.id,
            title=form.title.data.strip(),
            amount_paise=to_paise(form.amount.data),
            payment_method=form.payment_method.data,
            date=form.date.data,
            description=(form.description.data or "").strip() or None,
        )
        db.session.add(income_item)
        db.session.commit()
        flash("Income record added successfully.", "success")
        return redirect(url_for("income.index"))

    # Filters
    search = request.args.get("q", "").strip()
    category_id = request.args.get("category_id", type=int)
    month = request.args.get("month", type=int)
    year = request.args.get("year", type=int)
    date_str = request.args.get("date", "").strip()

    query = Income.query.filter_by(user_id=current_user.id)
    if search:
        like_q = f"%{search}%"
        query = query.filter(
            or_(Income.title.ilike(like_q), Income.description.ilike(like_q))
        )
    if category_id:
        query = query.filter(Income.category_id == category_id)
    if date_str:
        try:
            d = datetime.strptime(date_str, "%Y-%m-%d").date()
            query = query.filter(Income.date == d)
        except ValueError:
            pass
    if month:
        query = query.filter(extract("month", Income.date) == month)
    if year:
        query = query.filter(extract("year", Income.date) == year)

    total_filtered_paise = int(
        query.with_entities(func.coalesce(func.sum(Income.amount_paise), 0)).scalar()
        or 0
    )

    page = request.args.get("page", 1, type=int)
    pagination = query.order_by(Income.date.desc(), Income.id.desc()).paginate(
        page=page, per_page=15, error_out=False
    )

    categories = (
        Category.query.filter_by(user_id=current_user.id, category_type="income")
        .order_by(Category.name.asc())
        .all()
    )

    today = date.today()
    month_total_paise = int(
        db.session.query(func.coalesce(func.sum(Income.amount_paise), 0))
        .filter(
            Income.user_id == current_user.id,
            extract("year", Income.date) == today.year,
            extract("month", Income.date) == today.month,
        )
        .scalar()
        or 0
    )

    return render_template(
        "income/index.html",
        form=form,
        items=pagination.items,
        pagination=pagination,
        categories=categories,
        month_choices=MONTH_CHOICES,
        payment_methods=PAYMENT_METHODS,
        total_filtered_paise=total_filtered_paise,
        month_total_paise=month_total_paise,
        filters={
            "q": search,
            "category_id": category_id,
            "month": month,
            "year": year,
            "date": date_str,
        },
        edit_item=None,
    )


@bp.route("/<int:income_id>/edit", methods=["GET", "POST"])
@login_required
def edit(income_id):
    item = Income.query.filter_by(id=income_id, user_id=current_user.id).first_or_404()
    if item.loan_payment_id is not None:
        flash(
            "This interest income is auto-linked to a loan repayment. Please edit it from the Loan page.",
            "info",
        )
        return redirect(url_for("loans.index"))

    form = IncomeForm(obj=item)
    form.category_id.choices = _income_category_choices(current_user.id)
    if request.method == "GET":
        form.amount.data = paise_to_decimal(item.amount_paise)

    if form.validate_on_submit():
        cat = Category.query.filter_by(
            id=form.category_id.data,
            user_id=current_user.id,
            category_type="income",
        ).first()
        if not cat:
            flash("Invalid income category.", "danger")
            return redirect(url_for("income.edit", income_id=item.id))

        item.title = form.title.data.strip()
        item.amount_paise = to_paise(form.amount.data)
        item.category_id = cat.id
        item.payment_method = form.payment_method.data
        item.date = form.date.data
        item.description = (form.description.data or "").strip() or None
        db.session.commit()
        flash("Income updated successfully.", "success")
        return redirect(url_for("income.index"))

    categories = (
        Category.query.filter_by(user_id=current_user.id, category_type="income")
        .order_by(Category.name.asc())
        .all()
    )
    items = (
        Income.query.filter_by(user_id=current_user.id)
        .order_by(Income.date.desc(), Income.id.desc())
        .limit(15)
        .all()
    )
    return render_template(
        "income/index.html",
        form=form,
        items=items,
        pagination=None,
        categories=categories,
        month_choices=MONTH_CHOICES,
        payment_methods=PAYMENT_METHODS,
        total_filtered_paise=sum(i.amount_paise for i in items),
        month_total_paise=0,
        filters={"q": "", "category_id": None, "month": None, "year": None, "date": ""},
        edit_item=item,
    )


@bp.route("/<int:income_id>/delete", methods=["POST"])
@login_required
def delete(income_id):
    item = Income.query.filter_by(id=income_id, user_id=current_user.id).first_or_404()
    if item.loan_payment_id is not None:
        flash(
            "This interest income is auto-linked to a loan repayment. Delete the repayment from the Loan page.",
            "warning",
        )
        return redirect(url_for("loans.index"))

    db.session.delete(item)
    db.session.commit()
    flash("Income record deleted.", "success")
    return redirect(url_for("income.index"))
