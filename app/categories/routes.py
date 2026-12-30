from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import func

from app.categories import bp
from app.extensions import db
from app.forms import CategoryForm
from app.models import Budget, Category, Expense, Income


@bp.route("/", methods=["GET", "POST"])
@login_required
def index():
    form = CategoryForm()
    if form.validate_on_submit():
        name = form.name.data.strip()
        ctype = form.category_type.data
        exists = Category.query.filter(
            Category.user_id == current_user.id,
            Category.category_type == ctype,
            func.lower(Category.name) == name.lower(),
        ).first()
        if exists:
            flash(f"A {ctype} category named '{name}' already exists.", "warning")
        else:
            db.session.add(
                Category(
                    user_id=current_user.id,
                    name=name,
                    category_type=ctype,
                    is_default=False,
                )
            )
            db.session.commit()
            flash(f"Category '{name}' added successfully.", "success")
            return redirect(url_for("categories.index"))

    income_categories = (
        Category.query.filter_by(user_id=current_user.id, category_type="income")
        .order_by(Category.is_default.desc(), Category.name.asc())
        .all()
    )
    expense_categories = (
        Category.query.filter_by(user_id=current_user.id, category_type="expense")
        .order_by(Category.is_default.desc(), Category.name.asc())
        .all()
    )
    return render_template(
        "categories/index.html",
        form=form,
        income_categories=income_categories,
        expense_categories=expense_categories,
    )


@bp.route("/<int:category_id>/edit", methods=["POST"])
@login_required
def edit(category_id):
    cat = Category.query.filter_by(id=category_id, user_id=current_user.id).first_or_404()
    new_name = request.form.get("name", "").strip()
    if not new_name or len(new_name) > 60:
        flash("Please enter a valid category name (1-60 characters).", "danger")
        return redirect(url_for("categories.index"))

    exists = Category.query.filter(
        Category.user_id == current_user.id,
        Category.category_type == cat.category_type,
        Category.id != cat.id,
        func.lower(Category.name) == new_name.lower(),
    ).first()
    if exists:
        flash(f"Another {cat.category_type} category named '{new_name}' already exists.", "warning")
        return redirect(url_for("categories.index"))

    cat.name = new_name
    db.session.commit()
    flash("Category renamed successfully.", "success")
    return redirect(url_for("categories.index"))


@bp.route("/<int:category_id>/delete", methods=["POST"])
@login_required
def delete(category_id):
    cat = Category.query.filter_by(id=category_id, user_id=current_user.id).first_or_404()
    reassign_to_id = request.form.get("reassign_to_id", type=int)

    in_use_income = Income.query.filter_by(user_id=current_user.id, category_id=cat.id).count()
    in_use_expense = Expense.query.filter_by(user_id=current_user.id, category_id=cat.id).count()
    in_use_budget = Budget.query.filter_by(user_id=current_user.id, category_id=cat.id).count()
    total_used = in_use_income + in_use_expense + in_use_budget

    if total_used > 0:
        if reassign_to_id and reassign_to_id != cat.id:
            target = Category.query.filter_by(
                id=reassign_to_id,
                user_id=current_user.id,
                category_type=cat.category_type,
            ).first()
            if not target:
                flash("Invalid reassignment category selected.", "danger")
                return redirect(url_for("categories.index"))
            Income.query.filter_by(user_id=current_user.id, category_id=cat.id).update(
                {"category_id": target.id}
            )
            Expense.query.filter_by(user_id=current_user.id, category_id=cat.id).update(
                {"category_id": target.id}
            )
            # Reassign budgets safely (remove duplicate if target already has budget for same month/year)
            for b in Budget.query.filter_by(user_id=current_user.id, category_id=cat.id).all():
                dup = Budget.query.filter_by(
                    user_id=current_user.id,
                    category_id=target.id,
                    month=b.month,
                    year=b.year,
                ).first()
                if dup:
                    db.session.delete(b)
                else:
                    b.category_id = target.id
            db.session.delete(cat)
            db.session.commit()
            flash(
                f"Records reassigned to '{target.name}' and category '{cat.name}' deleted.",
                "success",
            )
            return redirect(url_for("categories.index"))

        flash(
            f"Cannot delete '{cat.name}' because it is used by {total_used} record(s). "
            "Please select a category to reassign them to first.",
            "warning",
        )
        return redirect(url_for("categories.index"))

    db.session.delete(cat)
    db.session.commit()
    flash(f"Category '{cat.name}' deleted.", "success")
    return redirect(url_for("categories.index"))
