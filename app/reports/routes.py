import calendar
from datetime import date, datetime

from flask import Response, render_template, request
from flask_login import current_user, login_required
from sqlalchemy import func

from app.extensions import db
from app.models import (
    Category,
    ChittyAuction,
    ChittyInstallment,
    Expense,
    Income,
    Loan,
    LoanPayment,
    SavingsContribution,
    SavingsGoal,
)
from app.reports import bp
from app.utils import (
    MONTH_CHOICES,
    build_expense_category_breakdown,
    build_monthly_series,
    collect_unified_transactions,
    format_inr,
    get_budget_status_rows,
    make_csv_content,
    paise_to_decimal,
    paise_to_rupees_float,
)


def _resolve_date_range(args):
    """Resolve daily / monthly / yearly / custom range filters cleanly."""
    today = date.today()
    period = args.get("period", "monthly").strip()
    month = args.get("month", today.month, type=int)
    year = args.get("year", today.year, type=int)
    if month < 1 or month > 12:
        month = today.month

    start_str = args.get("start_date", "").strip()
    end_str = args.get("end_date", "").strip()
    day_str = args.get("day", today.isoformat()).strip()

    if period == "daily":
        try:
            d = datetime.strptime(day_str, "%Y-%m-%d").date()
        except ValueError:
            d = today
        return period, d, d, f"Daily Report ({d.strftime('%d %b %Y')})", month, year, day_str

    if period == "yearly":
        s = date(year, 1, 1)
        e = date(year, 12, 31)
        return period, s, e, f"Yearly Report ({year})", month, year, day_str

    if period == "custom" and start_str and end_str:
        try:
            s = datetime.strptime(start_str, "%Y-%m-%d").date()
            e = datetime.strptime(end_str, "%Y-%m-%d").date()
            if s > e:
                s, e = e, s
            return (
                period,
                s,
                e,
                f"Custom Report ({s.strftime('%d %b %Y')} - {e.strftime('%d %b %Y')})",
                month,
                year,
                day_str,
            )
        except ValueError:
            pass

    last_day = calendar.monthrange(year, month)[1]
    s = date(year, month, 1)
    e = date(year, month, last_day)
    return (
        "monthly",
        s,
        e,
        f"Monthly Report ({calendar.month_name[month]} {year})",
        month,
        year,
        day_str,
    )


def _gather_report_context(user_id, start_date, end_date, month, year, category_id=None):
    def s_sum(model, col, date_col, extra_filters=()):
        q = db.session.query(func.coalesce(func.sum(col), 0)).filter(
            model.user_id == user_id,
            date_col >= start_date,
            date_col <= end_date,
            *extra_filters,
        )
        return int(q.scalar() or 0)

    inc_filters = (Income.category_id == category_id,) if category_id else ()
    exp_filters = (Expense.category_id == category_id,) if category_id else ()

    income_total = s_sum(Income, Income.amount_paise, Income.date, inc_filters)
    expense_total = s_sum(Expense, Expense.amount_paise, Expense.date, exp_filters)
    savings_total = s_sum(
        SavingsContribution, SavingsContribution.amount_paise, SavingsContribution.date
    )
    chitty_paid_total = s_sum(
        ChittyInstallment, ChittyInstallment.paid_amount_paise, ChittyInstallment.payment_date
    )
    chitty_prize_total = s_sum(
        ChittyAuction,
        ChittyAuction.prize_amount_paise,
        ChittyAuction.prize_received_date,
        (ChittyAuction.prize_received_date.isnot(None),),
    )

    borrowed_repaid = int(
        db.session.query(func.coalesce(func.sum(LoanPayment.principal_paise), 0))
        .join(Loan, LoanPayment.loan_id == Loan.id)
        .filter(
            LoanPayment.user_id == user_id,
            Loan.loan_type == "borrowed",
            LoanPayment.payment_date >= start_date,
            LoanPayment.payment_date <= end_date,
        )
        .scalar()
        or 0
    )
    lent_received = int(
        db.session.query(func.coalesce(func.sum(LoanPayment.principal_paise), 0))
        .join(Loan, LoanPayment.loan_id == Loan.id)
        .filter(
            LoanPayment.user_id == user_id,
            Loan.loan_type == "lent",
            LoanPayment.payment_date >= start_date,
            LoanPayment.payment_date <= end_date,
        )
        .scalar()
        or 0
    )
    borrowed_new = s_sum(
        Loan, Loan.principal_paise, Loan.start_date, (Loan.loan_type == "borrowed",)
    )
    lent_new = s_sum(
        Loan, Loan.principal_paise, Loan.start_date, (Loan.loan_type == "lent",)
    )

    regular_net = income_total - expense_total
    financing_net = (
        chitty_prize_total - chitty_paid_total + borrowed_new - lent_new + lent_received - borrowed_repaid
    )
    net_cash_flow = regular_net - savings_total + financing_net

    category_breakdown = build_expense_category_breakdown(
        user_id, start_date=start_date, end_date=end_date
    )
    budget_rows = get_budget_status_rows(user_id, month, year)
    savings_goals = SavingsGoal.query.filter_by(user_id=user_id).order_by(SavingsGoal.name.asc()).all()
    chitty_payments = (
        ChittyInstallment.query.filter(
            ChittyInstallment.user_id == user_id,
            ChittyInstallment.payment_date >= start_date,
            ChittyInstallment.payment_date <= end_date,
        )
        .order_by(ChittyInstallment.payment_date.desc())
        .all()
    )
    loan_payments = (
        LoanPayment.query.filter(
            LoanPayment.user_id == user_id,
            LoanPayment.payment_date >= start_date,
            LoanPayment.payment_date <= end_date,
        )
        .order_by(LoanPayment.payment_date.desc())
        .all()
    )
    tx_rows = collect_unified_transactions(
        user_id, start_date=start_date, end_date=end_date
    )
    monthly_series = build_monthly_series(user_id, months_back=6, ref_date=end_date)

    # Chart.js serialized structures
    budget_chart = {
        "labels": [r["label"] for r in budget_rows],
        "limits": [paise_to_rupees_float(r["limit_paise"]) for r in budget_rows],
        "spent": [paise_to_rupees_float(r["spent_paise"]) for r in budget_rows],
    }
    savings_chart = {
        "labels": [g.name for g in savings_goals],
        "saved": [paise_to_rupees_float(g.saved_amount_paise) for g in savings_goals],
        "remaining": [paise_to_rupees_float(g.remaining_amount_paise) for g in savings_goals],
    }

    return {
        "income_total": income_total,
        "expense_total": expense_total,
        "savings_total": savings_total,
        "chitty_paid_total": chitty_paid_total,
        "chitty_prize_total": chitty_prize_total,
        "borrowed_new": borrowed_new,
        "lent_new": lent_new,
        "borrowed_repaid": borrowed_repaid,
        "lent_received": lent_received,
        "regular_net": regular_net,
        "financing_net": financing_net,
        "net_cash_flow": net_cash_flow,
        "category_breakdown": category_breakdown,
        "budget_rows": budget_rows,
        "savings_goals": savings_goals,
        "chitty_payments": chitty_payments,
        "loan_payments": loan_payments,
        "tx_rows": tx_rows,
        "monthly_series": monthly_series,
        "budget_chart": budget_chart,
        "savings_chart": savings_chart,
    }


@bp.route("/")
@login_required
def index():
    period, start_date, end_date, report_title, month, year, day_str = _resolve_date_range(
        request.args
    )
    category_id = request.args.get("category_id", type=int)
    ctx = _gather_report_context(
        current_user.id, start_date, end_date, month, year, category_id=category_id
    )
    categories = (
        Category.query.filter_by(user_id=current_user.id)
        .order_by(Category.category_type.asc(), Category.name.asc())
        .all()
    )
    return render_template(
        "reports/index.html",
        period=period,
        start_date=start_date,
        end_date=end_date,
        day_str=day_str,
        month=month,
        year=year,
        category_id=category_id,
        report_title=report_title,
        month_choices=MONTH_CHOICES,
        categories=categories,
        **ctx,
    )


@bp.route("/print")
@login_required
def print_report():
    period, start_date, end_date, report_title, month, year, day_str = _resolve_date_range(
        request.args
    )
    category_id = request.args.get("category_id", type=int)
    ctx = _gather_report_context(
        current_user.id, start_date, end_date, month, year, category_id=category_id
    )
    return render_template(
        "reports/print_report.html",
        report_title=report_title,
        start_date=start_date,
        end_date=end_date,
        **ctx,
    )


@bp.route("/export/<string:export_type>")
@login_required
def export_csv(export_type):
    period, start_date, end_date, report_title, month, year, _ = _resolve_date_range(
        request.args
    )
    prefix = f"{export_type}_{start_date.isoformat()}_to_{end_date.isoformat()}"

    if export_type == "income":
        rows = (
            Income.query.filter(
                Income.user_id == current_user.id,
                Income.date >= start_date,
                Income.date <= end_date,
            )
            .order_by(Income.date.desc())
            .all()
        )
        csv_text = make_csv_content(
            ["Date", "Title", "Category", "Payment Method", "Amount (INR)", "Description"],
            [
                [
                    r.date.isoformat(),
                    r.title,
                    r.category.name if r.category else "",
                    r.payment_method,
                    f"{paise_to_decimal(r.amount_paise):.2f}",
                    r.description or "",
                ]
                for r in rows
            ],
        )
    elif export_type == "expenses":
        rows = (
            Expense.query.filter(
                Expense.user_id == current_user.id,
                Expense.date >= start_date,
                Expense.date <= end_date,
            )
            .order_by(Expense.date.desc())
            .all()
        )
        csv_text = make_csv_content(
            ["Date", "Title", "Category", "Payment Method", "Amount (INR)", "Description"],
            [
                [
                    r.date.isoformat(),
                    r.title,
                    r.category.name if r.category else "",
                    r.payment_method,
                    f"{paise_to_decimal(r.amount_paise):.2f}",
                    r.description or "",
                ]
                for r in rows
            ],
        )
    elif export_type == "transactions":
        rows = collect_unified_transactions(
            current_user.id, start_date=start_date, end_date=end_date
        )
        csv_text = make_csv_content(
            ["Date", "Type", "Direction", "Title", "Category", "Payment Method", "Amount (INR)", "Description"],
            [
                [
                    r["date"].isoformat(),
                    r["type_label"],
                    "Inflow" if r["direction"] == "in" else "Outflow",
                    r["title"],
                    r["category"],
                    r["payment_method"],
                    f"{paise_to_decimal(r['amount_paise']):.2f}",
                    r["description"],
                ]
                for r in rows
            ],
        )
    elif export_type == "chitty":
        rows = (
            ChittyInstallment.query.filter(
                ChittyInstallment.user_id == current_user.id,
                ChittyInstallment.payment_date >= start_date,
                ChittyInstallment.payment_date <= end_date,
            )
            .order_by(ChittyInstallment.payment_date.desc())
            .all()
        )
        csv_text = make_csv_content(
            [
                "Payment Date",
                "Chitty Name",
                "Installment #",
                "Standard (INR)",
                "Dividend (INR)",
                "Auction Discount (INR)",
                "Actual Paid (INR)",
                "Method",
            ],
            [
                [
                    r.payment_date.isoformat(),
                    r.chitty.name,
                    r.installment_number,
                    f"{paise_to_decimal(r.standard_amount_paise):.2f}",
                    f"{paise_to_decimal(r.dividend_paise):.2f}",
                    f"{paise_to_decimal(r.auction_discount_paise):.2f}",
                    f"{paise_to_decimal(r.paid_amount_paise):.2f}",
                    r.payment_method,
                ]
                for r in rows
            ],
        )
    elif export_type == "loans":
        rows = (
            LoanPayment.query.filter(
                LoanPayment.user_id == current_user.id,
                LoanPayment.payment_date >= start_date,
                LoanPayment.payment_date <= end_date,
            )
            .order_by(LoanPayment.payment_date.desc())
            .all()
        )
        csv_text = make_csv_content(
            [
                "Payment Date",
                "Loan Name",
                "Type",
                "Counterparty",
                "Principal (INR)",
                "Interest (INR)",
                "Total (INR)",
                "Method",
            ],
            [
                [
                    r.payment_date.isoformat(),
                    r.loan.name,
                    r.loan.loan_type.title(),
                    r.loan.counterparty_name,
                    f"{paise_to_decimal(r.principal_paise):.2f}",
                    f"{paise_to_decimal(r.interest_paise):.2f}",
                    f"{paise_to_decimal(r.total_paise):.2f}",
                    r.payment_method,
                ]
                for r in rows
            ],
        )
    elif export_type == "summary":
        ctx = _gather_report_context(current_user.id, start_date, end_date, month, year)
        csv_text = make_csv_content(
            ["Metric", "Amount (INR)", "Formatted"],
            [
                ["Regular Income (incl. interest received)", f"{paise_to_decimal(ctx['income_total']):.2f}", format_inr(ctx["income_total"], current_user.currency_symbol)],
                ["Regular Expenses (incl. interest paid)", f"{paise_to_decimal(ctx['expense_total']):.2f}", format_inr(ctx["expense_total"], current_user.currency_symbol)],
                ["Net Operating (Income - Expenses)", f"{paise_to_decimal(ctx['regular_net']):.2f}", format_inr(ctx["regular_net"], current_user.currency_symbol)],
                ["Savings Transfers", f"{paise_to_decimal(ctx['savings_total']):.2f}", format_inr(ctx["savings_total"], current_user.currency_symbol)],
                ["Chitty Installments Paid", f"{paise_to_decimal(ctx['chitty_paid_total']):.2f}", format_inr(ctx["chitty_paid_total"], current_user.currency_symbol)],
                ["Chitty Prize Received", f"{paise_to_decimal(ctx['chitty_prize_total']):.2f}", format_inr(ctx["chitty_prize_total"], current_user.currency_symbol)],
                ["Borrowed Loan Principal In", f"{paise_to_decimal(ctx['borrowed_new']):.2f}", format_inr(ctx["borrowed_new"], current_user.currency_symbol)],
                ["Lent Loan Principal Out", f"{paise_to_decimal(ctx['lent_new']):.2f}", format_inr(ctx["lent_new"], current_user.currency_symbol)],
                ["Borrowed Loan Principal Repaid", f"{paise_to_decimal(ctx['borrowed_repaid']):.2f}", format_inr(ctx["borrowed_repaid"], current_user.currency_symbol)],
                ["Lent Loan Principal Received", f"{paise_to_decimal(ctx['lent_received']):.2f}", format_inr(ctx["lent_received"], current_user.currency_symbol)],
                ["Net Financing Cash Flow", f"{paise_to_decimal(ctx['financing_net']):.2f}", format_inr(ctx["financing_net"], current_user.currency_symbol)],
                ["Total Net Cash Flow", f"{paise_to_decimal(ctx['net_cash_flow']):.2f}", format_inr(ctx["net_cash_flow"], current_user.currency_symbol)],
            ],
        )
    else:
        return Response("Unsupported export type.", status=400)

    return Response(
        csv_text,
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{prefix}.csv"'},
    )
