from datetime import datetime
from math import ceil

from flask import render_template, request
from flask_login import current_user, login_required

from app.models import Category
from app.transactions import bp
from app.utils import PAYMENT_METHODS, collect_unified_transactions


@bp.route("/")
@login_required
def index():
    tx_type = request.args.get("type", "all").strip()
    category_name = request.args.get("category", "all").strip()
    payment_method = request.args.get("payment_method", "all").strip()
    start_str = request.args.get("start_date", "").strip()
    end_str = request.args.get("end_date", "").strip()
    search = request.args.get("q", "").strip()
    sort_by = request.args.get("sort", "date_desc").strip()
    page = max(1, request.args.get("page", 1, type=int))
    per_page = 15

    start_date = None
    end_date = None
    if start_str:
        try:
            start_date = datetime.strptime(start_str, "%Y-%m-%d").date()
        except ValueError:
            start_date = None
    if end_str:
        try:
            end_date = datetime.strptime(end_str, "%Y-%m-%d").date()
        except ValueError:
            end_date = None

    all_items = collect_unified_transactions(
        current_user.id,
        tx_type=tx_type,
        category_name=category_name,
        payment_method=payment_method,
        start_date=start_date,
        end_date=end_date,
        search=search,
        sort_by=sort_by,
    )

    total_in = sum(i["amount_paise"] for i in all_items if i["direction"] == "in")
    total_out = sum(i["amount_paise"] for i in all_items if i["direction"] == "out")
    total_count = len(all_items)
    total_pages = max(1, ceil(total_count / per_page))
    page = min(page, total_pages)
    start_idx = (page - 1) * per_page
    items = all_items[start_idx : start_idx + per_page]

    user_cats = sorted(
        {c.name for c in Category.query.filter_by(user_id=current_user.id).all()}
        | {"Savings", "Chitty", "Chitty Prize", "Loan Principal"}
    )

    return render_template(
        "transactions/index.html",
        items=items,
        total_count=total_count,
        total_in=total_in,
        total_out=total_out,
        page=page,
        total_pages=total_pages,
        categories=user_cats,
        payment_methods=PAYMENT_METHODS,
        filters={
            "type": tx_type,
            "category": category_name,
            "payment_method": payment_method,
            "start_date": start_str,
            "end_date": end_str,
            "q": search,
            "sort": sort_by,
        },
    )
