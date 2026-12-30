import calendar
import csv
import io
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from flask import url_for
from sqlalchemy import extract, func

from app.extensions import db
from app.models import (
    Budget,
    Category,
    Chitty,
    ChittyAuction,
    ChittyInstallment,
    Expense,
    Income,
    Loan,
    LoanPayment,
    Notification,
    SavingsContribution,
    SavingsGoal,
)

PAYMENT_METHODS = [
    ("Cash", "Cash"),
    ("UPI", "UPI"),
    ("Debit card", "Debit card"),
    ("Credit card", "Credit card"),
    ("Bank transfer", "Bank transfer"),
    ("Other", "Other"),
]

DEFAULT_INCOME_CATEGORIES = [
    "Salary",
    "Business",
    "Freelance",
    "Scholarship",
    "Gift",
    "Investment income",
    "Interest income",
    "Other income",
]

DEFAULT_EXPENSE_CATEGORIES = [
    "Food",
    "Travel",
    "Shopping",
    "Education",
    "Rent",
    "Medical",
    "Entertainment",
    "Electricity and bills",
    "Mobile recharge",
    "Groceries",
    "Loan interest",
    "Other expenses",
]

MONTH_CHOICES = [(i, calendar.month_name[i]) for i in range(1, 13)]


def to_paise(amount_value):
    """Convert a Decimal/float/int/str rupee amount safely to integer paise."""
    if amount_value is None or str(amount_value).strip() == "":
        return 0
    try:
        dec = Decimal(str(amount_value).strip().replace(",", ""))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError("Invalid monetary amount.") from exc
    if not dec.is_finite():
        raise ValueError("Amount must be a valid finite number.")
    return int((dec * Decimal(100)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def paise_to_rupees_float(paise):
    """Convert integer paise to float rupees (for Chart.js JSON only)."""
    return round(int(paise or 0) / 100.0, 2)


def paise_to_decimal(paise):
    """Convert integer paise to Decimal rupees with 2 decimal places."""
    return (Decimal(int(paise or 0)) / Decimal(100)).quantize(Decimal("0.01"))


def format_indian_number(amount_paise):
    """Format paise into Indian comma grouping (e.g., 10000000 -> 1,00,000.00)."""
    value = int(amount_paise or 0)
    sign = "-" if value < 0 else ""
    value = abs(value)
    rupees = value // 100
    paise = value % 100

    rupees_str = str(rupees)
    if len(rupees_str) > 3:
        last_three = rupees_str[-3:]
        rest = rupees_str[:-3]
        groups = []
        while len(rest) > 2:
            groups.insert(0, rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.insert(0, rest)
        formatted_rupees = ",".join(groups) + "," + last_three
    else:
        formatted_rupees = rupees_str

    return f"{sign}{formatted_rupees}.{paise:02d}"


def format_inr(amount_paise, symbol="₹"):
    """Format paise as a currency string with Indian grouping."""
    value = int(amount_paise or 0)
    if value < 0:
        return f"-{symbol}{format_indian_number(abs(value))}"
    return f"{symbol}{format_indian_number(value)}"


def seed_default_categories(user):
    """Create default income and expense categories for a newly registered user."""
    existing = {
        (c.name.lower(), c.category_type)
        for c in Category.query.filter_by(user_id=user.id).all()
    }
    created = 0
    for name in DEFAULT_INCOME_CATEGORIES:
        if (name.lower(), "income") not in existing:
            db.session.add(
                Category(
                    user_id=user.id,
                    name=name,
                    category_type="income",
                    is_default=True,
                )
            )
            created += 1
    for name in DEFAULT_EXPENSE_CATEGORIES:
        if (name.lower(), "expense") not in existing:
            db.session.add(
                Category(
                    user_id=user.id,
                    name=name,
                    category_type="expense",
                    is_default=True,
                )
            )
            created += 1
    if created:
        db.session.commit()


def get_or_create_category(user_id, name, category_type, is_default=True):
    """Fetch a user's category by name/type (case-insensitive) or create it."""
    cat = Category.query.filter(
        Category.user_id == user_id,
        Category.category_type == category_type,
        func.lower(Category.name) == name.lower(),
    ).first()
    if cat:
        return cat
    cat = Category(
        user_id=user_id,
        name=name,
        category_type=category_type,
        is_default=is_default,
    )
    db.session.add(cat)
    db.session.flush()
    return cat


def sync_loan_payment_interest_record(loan_payment):
    """Ensure interest portion is tracked once as Income (lent) or Expense (borrowed)."""
    loan = loan_payment.loan
    if loan.loan_type == "borrowed":
        # Remove any stray income link
        if loan_payment.linked_income:
            db.session.delete(loan_payment.linked_income)
        if loan_payment.interest_paise > 0:
            cat = get_or_create_category(loan_payment.user_id, "Loan interest", "expense")
            title = f"Interest paid - {loan.name}"
            desc = (
                loan_payment.note
                or f"Auto-linked interest portion for borrowed loan '{loan.name}'."
            )
            if loan_payment.linked_expense:
                loan_payment.linked_expense.amount_paise = loan_payment.interest_paise
                loan_payment.linked_expense.date = loan_payment.payment_date
                loan_payment.linked_expense.payment_method = loan_payment.payment_method
                loan_payment.linked_expense.title = title
                loan_payment.linked_expense.description = desc
                loan_payment.linked_expense.category_id = cat.id
            else:
                db.session.add(
                    Expense(
                        user_id=loan_payment.user_id,
                        category_id=cat.id,
                        title=title,
                        amount_paise=loan_payment.interest_paise,
                        payment_method=loan_payment.payment_method,
                        date=loan_payment.payment_date,
                        description=desc,
                        loan_payment_id=loan_payment.id,
                    )
                )
        elif loan_payment.linked_expense:
            db.session.delete(loan_payment.linked_expense)
    else:
        # Lent loan: interest received is income
        if loan_payment.linked_expense:
            db.session.delete(loan_payment.linked_expense)
        if loan_payment.interest_paise > 0:
            cat = get_or_create_category(loan_payment.user_id, "Interest income", "income")
            title = f"Interest received - {loan.name}"
            desc = (
                loan_payment.note
                or f"Auto-linked interest portion for lent loan '{loan.name}'."
            )
            if loan_payment.linked_income:
                loan_payment.linked_income.amount_paise = loan_payment.interest_paise
                loan_payment.linked_income.date = loan_payment.payment_date
                loan_payment.linked_income.payment_method = loan_payment.payment_method
                loan_payment.linked_income.title = title
                loan_payment.linked_income.description = desc
                loan_payment.linked_income.category_id = cat.id
            else:
                db.session.add(
                    Income(
                        user_id=loan_payment.user_id,
                        category_id=cat.id,
                        title=title,
                        amount_paise=loan_payment.interest_paise,
                        payment_method=loan_payment.payment_method,
                        date=loan_payment.payment_date,
                        description=desc,
                        loan_payment_id=loan_payment.id,
                    )
                )
        elif loan_payment.linked_income:
            db.session.delete(loan_payment.linked_income)


def calculate_user_summary(user_id, ref_date=None):
    """Compute all core financial totals dynamically with zero double-counting."""
    if ref_date is None:
        ref_date = date.today()
    month = ref_date.month
    year = ref_date.year

    def scalar_sum(model, col, *filters):
        q = db.session.query(func.coalesce(func.sum(col), 0)).filter(*filters)
        return int(q.scalar() or 0)

    # Regular income (includes linked interest received on lent loans)
    total_income = scalar_sum(Income, Income.amount_paise, Income.user_id == user_id)
    regular_income_only = scalar_sum(
        Income,
        Income.amount_paise,
        Income.user_id == user_id,
        Income.loan_payment_id.is_(None),
    )
    interest_received_total = total_income - regular_income_only

    # Regular expenses (includes linked interest paid on borrowed loans)
    total_expenses = scalar_sum(Expense, Expense.amount_paise, Expense.user_id == user_id)
    regular_expenses_only = scalar_sum(
        Expense,
        Expense.amount_paise,
        Expense.user_id == user_id,
        Expense.loan_payment_id.is_(None),
    )
    interest_paid_total = total_expenses - regular_expenses_only

    # Savings transfers
    total_savings = scalar_sum(
        SavingsContribution,
        SavingsContribution.amount_paise,
        SavingsContribution.user_id == user_id,
    )

    # Chitty cash flows
    total_chitty_paid = scalar_sum(
        ChittyInstallment,
        ChittyInstallment.paid_amount_paise,
        ChittyInstallment.user_id == user_id,
    )
    current_month_chitty_paid = scalar_sum(
        ChittyInstallment,
        ChittyInstallment.paid_amount_paise,
        ChittyInstallment.user_id == user_id,
        extract("year", ChittyInstallment.payment_date) == year,
        extract("month", ChittyInstallment.payment_date) == month,
    )
    total_chitty_prize = scalar_sum(
        ChittyAuction,
        ChittyAuction.prize_amount_paise,
        ChittyAuction.user_id == user_id,
        ChittyAuction.prize_received_date.isnot(None),
    )

    # Loan principal cash flows (interest is already inside Income/Expense!)
    borrowed_principal_in = scalar_sum(
        Loan,
        Loan.principal_paise,
        Loan.user_id == user_id,
        Loan.loan_type == "borrowed",
    )
    lent_principal_out = scalar_sum(
        Loan,
        Loan.principal_paise,
        Loan.user_id == user_id,
        Loan.loan_type == "lent",
    )

    borrowed_principal_repaid = int(
        db.session.query(func.coalesce(func.sum(LoanPayment.principal_paise), 0))
        .join(Loan, LoanPayment.loan_id == Loan.id)
        .filter(LoanPayment.user_id == user_id, Loan.loan_type == "borrowed")
        .scalar()
        or 0
    )
    lent_principal_received = int(
        db.session.query(func.coalesce(func.sum(LoanPayment.principal_paise), 0))
        .join(Loan, LoanPayment.loan_id == Loan.id)
        .filter(LoanPayment.user_id == user_id, Loan.loan_type == "lent")
        .scalar()
        or 0
    )

    # Available balance (strict cash-flow formula, zero double-counting)
    available_balance = (
        total_income
        - total_expenses
        - total_savings
        - total_chitty_paid
        + total_chitty_prize
        + borrowed_principal_in
        - lent_principal_out
        - borrowed_principal_repaid
        + lent_principal_received
    )

    # Active loan pending amounts (total repayment outstanding)
    active_borrowed_loans = Loan.query.filter_by(
        user_id=user_id, loan_type="borrowed", status="active"
    ).all()
    active_lent_loans = Loan.query.filter_by(
        user_id=user_id, loan_type="lent", status="active"
    ).all()
    pending_borrowed = sum(l.outstanding_paise for l in active_borrowed_loans)
    pending_lent = sum(l.outstanding_paise for l in active_lent_loans)

    # Current month totals
    month_income = scalar_sum(
        Income,
        Income.amount_paise,
        Income.user_id == user_id,
        extract("year", Income.date) == year,
        extract("month", Income.date) == month,
    )
    month_expenses = scalar_sum(
        Expense,
        Expense.amount_paise,
        Expense.user_id == user_id,
        extract("year", Expense.date) == year,
        extract("month", Expense.date) == month,
    )

    # Current month budget utilization
    overall_budget = Budget.query.filter(
        Budget.user_id == user_id,
        Budget.category_id.is_(None),
        Budget.month == month,
        Budget.year == year,
    ).first()
    cat_budgets = Budget.query.filter(
        Budget.user_id == user_id,
        Budget.category_id.isnot(None),
        Budget.month == month,
        Budget.year == year,
    ).all()
    if overall_budget:
        total_monthly_budget = overall_budget.amount_paise
    else:
        total_monthly_budget = sum(b.amount_paise for b in cat_budgets)

    remaining_monthly_budget = total_monthly_budget - month_expenses
    budget_utilization_pct = (
        round((month_expenses / total_monthly_budget) * 100, 1)
        if total_monthly_budget > 0
        else 0.0
    )

    # Active counts
    active_goals = SavingsGoal.query.filter_by(user_id=user_id, status="active").all()
    active_chitties = Chitty.query.filter_by(user_id=user_id, status="active").all()
    active_loans = Loan.query.filter_by(user_id=user_id, status="active").all()

    return {
        "total_income": total_income,
        "regular_income_only": regular_income_only,
        "interest_received_total": interest_received_total,
        "total_expenses": total_expenses,
        "regular_expenses_only": regular_expenses_only,
        "interest_paid_total": interest_paid_total,
        "available_balance": available_balance,
        "total_savings": total_savings,
        "total_chitty_paid": total_chitty_paid,
        "current_month_chitty_paid": current_month_chitty_paid,
        "total_chitty_prize": total_chitty_prize,
        "borrowed_principal_in": borrowed_principal_in,
        "lent_principal_out": lent_principal_out,
        "borrowed_principal_repaid": borrowed_principal_repaid,
        "lent_principal_received": lent_principal_received,
        "pending_borrowed": pending_borrowed,
        "pending_lent": pending_lent,
        "month_income": month_income,
        "month_expenses": month_expenses,
        "total_monthly_budget": total_monthly_budget,
        "remaining_monthly_budget": remaining_monthly_budget,
        "budget_utilization_pct": budget_utilization_pct,
        "overall_budget": overall_budget,
        "active_goals_count": len(active_goals),
        "active_chitties_count": len(active_chitties),
        "active_loans_count": len(active_loans),
        "active_goals": active_goals,
        "active_chitties": active_chitties,
        "active_loans": active_loans,
    }


def get_budget_spent_paise(user_id, month, year, category_id=None):
    """Return total expense paise matching a budget's period and optional category."""
    filters = [
        Expense.user_id == user_id,
        extract("year", Expense.date) == year,
        extract("month", Expense.date) == month,
    ]
    if category_id is not None:
        filters.append(Expense.category_id == category_id)
    val = (
        db.session.query(func.coalesce(func.sum(Expense.amount_paise), 0))
        .filter(*filters)
        .scalar()
    )
    return int(val or 0)


def get_budget_status_rows(user_id, month, year):
    """Return enriched budget utilization dictionaries for a given month/year."""
    budgets = (
        Budget.query.filter_by(user_id=user_id, month=month, year=year)
        .order_by(Budget.category_id.isnot(None), Budget.id.asc())
        .all()
    )
    rows = []
    for b in budgets:
        spent = get_budget_spent_paise(user_id, month, year, b.category_id)
        remaining = b.amount_paise - spent
        pct = round((spent / b.amount_paise) * 100, 1) if b.amount_paise > 0 else 0.0
        if pct >= 100:
            state = "danger"
            state_label = "Exceeded"
        elif pct >= 70:
            state = "warning"
            state_label = "Near limit"
        else:
            state = "success"
            state_label = "On track"
        rows.append(
            {
                "budget": b,
                "label": b.label,
                "is_overall": b.is_overall,
                "limit_paise": b.amount_paise,
                "spent_paise": spent,
                "remaining_paise": remaining,
                "percent": pct,
                "bar_percent": min(100.0, pct),
                "state": state,
                "state_label": state_label,
            }
        )
    return rows


def get_upcoming_and_overdue_items(user_id, reminder_days=7):
    """Gather upcoming and overdue chitty installments, loan EMIs, and savings deadlines."""
    today = date.today()
    horizon = today + timedelta(days=reminder_days)
    upcoming = []
    overdue = []

    # Chitty installments
    active_chitties = Chitty.query.filter_by(user_id=user_id, status="active").all()
    for chitty in active_chitties:
        unpaid = chitty.unpaid_schedule
        # Add overdue items (limit oldest 3 per chitty on dashboard for clarity)
        for item in [u for u in unpaid if u["is_overdue"]]:
            overdue.append(
                {
                    "module": "Chitty",
                    "title": f"{chitty.name} (Inst #{item['installment_number']})",
                    "due_date": item["due_date"],
                    "amount_paise": item["standard_amount_paise"],
                    "url": url_for("chitty.detail", chitty_id=chitty.id),
                    "badge_class": "danger",
                }
            )
        # Add next upcoming unpaid installment if within horizon
        future_unpaid = [u for u in unpaid if not u["is_overdue"]]
        if future_unpaid:
            nxt = future_unpaid[0]
            if nxt["due_date"] <= horizon:
                upcoming.append(
                    {
                        "module": "Chitty",
                        "title": f"{chitty.name} (Inst #{nxt['installment_number']})",
                        "due_date": nxt["due_date"],
                        "amount_paise": nxt["standard_amount_paise"],
                        "url": url_for("chitty.detail", chitty_id=chitty.id),
                        "badge_class": "primary",
                    }
                )

    # Loans
    active_loans = Loan.query.filter_by(user_id=user_id, status="active").all()
    for loan in active_loans:
        if loan.outstanding_paise <= 0:
            continue
        due = loan.next_emi_date
        if not due:
            continue
        amount = loan.monthly_emi_paise or loan.outstanding_paise
        label = (
            f"{loan.name} (EMI)"
            if loan.monthly_emi_paise
            else f"{loan.name} (Due)"
        )
        entry = {
            "module": "Loan (" + loan.loan_type.title() + ")",
            "title": label,
            "due_date": due,
            "amount_paise": amount,
            "url": url_for("loans.detail", loan_id=loan.id),
            "badge_class": "danger" if due < today else "warning",
        }
        if due < today:
            overdue.append(entry)
        elif due <= horizon:
            upcoming.append(entry)

    # Savings goals deadlines
    active_goals = SavingsGoal.query.filter_by(user_id=user_id, status="active").all()
    for goal in active_goals:
        if goal.target_date and goal.remaining_amount_paise > 0:
            if today <= goal.target_date <= horizon:
                upcoming.append(
                    {
                        "module": "Savings",
                        "title": f"{goal.name} deadline",
                        "due_date": goal.target_date,
                        "amount_paise": goal.remaining_amount_paise,
                        "url": url_for("savings.detail", goal_id=goal.id),
                        "badge_class": "info",
                    }
                )

    overdue.sort(key=lambda x: x["due_date"])
    upcoming.sort(key=lambda x: x["due_date"])
    return upcoming, overdue


def collect_unified_transactions(
    user_id,
    tx_type=None,
    category_name=None,
    payment_method=None,
    start_date=None,
    end_date=None,
    search=None,
    sort_by="date_desc",
):
    """Build a unified chronological list combining all financial flows cleanly."""
    items = []

    # 1. Income (includes auto-linked interest received on lent loans)
    for inc in Income.query.filter_by(user_id=user_id).all():
        is_interest = inc.loan_payment_id is not None
        items.append(
            {
                "id": inc.id,
                "record_type": "interest_income" if is_interest else "income",
                "type_label": "Interest Income" if is_interest else "Income",
                "direction": "in",
                "title": inc.title,
                "category": inc.category.name if inc.category else "Income",
                "payment_method": inc.payment_method,
                "date": inc.date,
                "amount_paise": inc.amount_paise,
                "description": inc.description or "",
                "detail_url": (
                    url_for(
                        "loans.detail",
                        loan_id=inc.linked_loan_payment.loan_id,
                    )
                    if is_interest and inc.linked_loan_payment
                    else url_for("income.index")
                ),
                "edit_url": None if is_interest else url_for("income.edit", income_id=inc.id),
                "delete_url": None if is_interest else url_for("income.delete", income_id=inc.id),
                "badge_class": "success",
            }
        )

    # 2. Expenses (includes auto-linked interest paid on borrowed loans)
    for exp in Expense.query.filter_by(user_id=user_id).all():
        is_interest = exp.loan_payment_id is not None
        items.append(
            {
                "id": exp.id,
                "record_type": "interest_expense" if is_interest else "expense",
                "type_label": "Loan Interest" if is_interest else "Expense",
                "direction": "out",
                "title": exp.title,
                "category": exp.category.name if exp.category else "Expense",
                "payment_method": exp.payment_method,
                "date": exp.date,
                "amount_paise": exp.amount_paise,
                "description": exp.description or "",
                "detail_url": (
                    url_for(
                        "loans.detail",
                        loan_id=exp.linked_loan_payment.loan_id,
                    )
                    if is_interest and exp.linked_loan_payment
                    else url_for("expenses.index")
                ),
                "edit_url": None if is_interest else url_for("expenses.edit", expense_id=exp.id),
                "delete_url": None if is_interest else url_for("expenses.delete", expense_id=exp.id),
                "badge_class": "danger",
            }
        )

    # 3. Savings Contributions (transfer into reserved savings)
    for sc in SavingsContribution.query.filter_by(user_id=user_id).all():
        items.append(
            {
                "id": sc.id,
                "record_type": "savings",
                "type_label": "Savings Transfer",
                "direction": "out",
                "title": f"Saved for {sc.goal.name}",
                "category": "Savings",
                "payment_method": sc.payment_method,
                "date": sc.date,
                "amount_paise": sc.amount_paise,
                "description": sc.note or "",
                "detail_url": url_for("savings.detail", goal_id=sc.goal_id),
                "edit_url": None,
                "delete_url": url_for("savings.delete_contribution", contribution_id=sc.id),
                "badge_class": "info",
            }
        )

    # 4. Chitty Installments (outflow)
    for ci in ChittyInstallment.query.filter_by(user_id=user_id).all():
        items.append(
            {
                "id": ci.id,
                "record_type": "chitty_payment",
                "type_label": "Chitty Payment",
                "direction": "out",
                "title": f"{ci.chitty.name} - Inst #{ci.installment_number}",
                "category": "Chitty",
                "payment_method": ci.payment_method,
                "date": ci.payment_date,
                "amount_paise": ci.paid_amount_paise,
                "description": ci.note or f"Dividend: {format_inr(ci.dividend_paise)}",
                "detail_url": url_for("chitty.detail", chitty_id=ci.chitty_id),
                "edit_url": None,
                "delete_url": url_for("chitty.delete_installment", installment_id=ci.id),
                "badge_class": "primary",
            }
        )

    # 5. Chitty Prizes Received (inflow, financing-related)
    for ca in (
        ChittyAuction.query.filter(
            ChittyAuction.user_id == user_id,
            ChittyAuction.prize_received_date.isnot(None),
            ChittyAuction.prize_amount_paise > 0,
        ).all()
    ):
        items.append(
            {
                "id": ca.id,
                "record_type": "chitty_prize",
                "type_label": "Chitty Prize",
                "direction": "in",
                "title": f"{ca.chitty.name} - Prize received",
                "category": "Chitty Prize",
                "payment_method": "Bank transfer",
                "date": ca.prize_received_date,
                "amount_paise": ca.prize_amount_paise,
                "description": ca.note or "Chitty prize receipt",
                "detail_url": url_for("chitty.detail", chitty_id=ca.chitty_id),
                "edit_url": None,
                "delete_url": None,
                "badge_class": "success",
            }
        )

    # 6. Loan Disbursements (principal only)
    for loan in Loan.query.filter_by(user_id=user_id).all():
        is_borrowed = loan.loan_type == "borrowed"
        items.append(
            {
                "id": loan.id,
                "record_type": "loan_disbursement",
                "type_label": "Loan Borrowed" if is_borrowed else "Loan Lent",
                "direction": "in" if is_borrowed else "out",
                "title": f"{loan.name} ({loan.counterparty_name})",
                "category": "Loan Principal",
                "payment_method": "Bank transfer",
                "date": loan.start_date,
                "amount_paise": loan.principal_paise,
                "description": loan.description or "",
                "detail_url": url_for("loans.detail", loan_id=loan.id),
                "edit_url": url_for("loans.edit", loan_id=loan.id),
                "delete_url": None,
                "badge_class": "warning",
            }
        )

    # 7. Loan Repayments (PRINCIPAL ONLY — interest is already listed above as Income/Expense!)
    for lp in LoanPayment.query.filter_by(user_id=user_id).all():
        if lp.principal_paise <= 0:
            continue
        is_borrowed = lp.loan.loan_type == "borrowed"
        items.append(
            {
                "id": lp.id,
                "record_type": "loan_repayment",
                "type_label": "Loan Repaid" if is_borrowed else "Loan Received",
                "direction": "out" if is_borrowed else "in",
                "title": f"{lp.loan.name} (Principal)",
                "category": "Loan Principal",
                "payment_method": lp.payment_method,
                "date": lp.payment_date,
                "amount_paise": lp.principal_paise,
                "description": lp.note or "",
                "detail_url": url_for("loans.detail", loan_id=lp.loan_id),
                "edit_url": None,
                "delete_url": url_for("loans.delete_payment", payment_id=lp.id),
                "badge_class": "secondary",
            }
        )

    # Apply filters
    if tx_type and tx_type != "all":
        if tx_type == "income":
            items = [i for i in items if i["record_type"] in ("income", "interest_income")]
        elif tx_type == "expense":
            items = [i for i in items if i["record_type"] in ("expense", "interest_expense")]
        elif tx_type == "chitty":
            items = [i for i in items if i["record_type"] in ("chitty_payment", "chitty_prize")]
        elif tx_type == "loan":
            items = [
                i
                for i in items
                if i["record_type"]
                in ("loan_disbursement", "loan_repayment", "interest_income", "interest_expense")
            ]
        else:
            items = [i for i in items if i["record_type"] == tx_type]

    if category_name and category_name != "all":
        items = [i for i in items if i["category"].lower() == category_name.lower()]
    if payment_method and payment_method != "all":
        items = [i for i in items if i["payment_method"].lower() == payment_method.lower()]
    if start_date:
        items = [i for i in items if i["date"] >= start_date]
    if end_date:
        items = [i for i in items if i["date"] <= end_date]
    if search:
        q = search.strip().lower()
        items = [
            i
            for i in items
            if q in i["title"].lower()
            or q in i["description"].lower()
            or q in i["category"].lower()
            or q in i["type_label"].lower()
        ]

    # Sort
    if sort_by == "date_asc":
        items.sort(key=lambda x: (x["date"], x["id"]))
    elif sort_by == "amount_desc":
        items.sort(key=lambda x: x["amount_paise"], reverse=True)
    elif sort_by == "amount_asc":
        items.sort(key=lambda x: x["amount_paise"])
    else:
        items.sort(key=lambda x: (x["date"], x["id"]), reverse=True)

    return items


def _create_notification_if_missing(
    user_id, notif_type, title, message, severity, link_url, dedupe_key
):
    exists = Notification.query.filter_by(user_id=user_id, dedupe_key=dedupe_key).first()
    if exists:
        return False
    db.session.add(
        Notification(
            user_id=user_id,
            notif_type=notif_type,
            title=title,
            message=message,
            severity=severity,
            link_url=link_url,
            dedupe_key=dedupe_key,
            is_read=False,
        )
    )
    return True


def sync_notifications_for_user(user):
    """Auto-generate deduplicated in-app reminders based on current dates and statuses."""
    today = date.today()
    reminder_days = max(1, min(30, user.reminder_days or 7))
    horizon = today + timedelta(days=reminder_days)
    created = 0

    # 1. Exceeded monthly budgets
    budget_rows = get_budget_status_rows(user.id, today.month, today.year)
    for row in budget_rows:
        if row["percent"] >= 100:
            b = row["budget"]
            created += _create_notification_if_missing(
                user_id=user.id,
                notif_type="budget_exceeded",
                title=f"Budget exceeded: {row['label']}",
                message=(
                    f"Spent {format_inr(row['spent_paise'], user.currency_symbol)} of "
                    f"{format_inr(row['limit_paise'], user.currency_symbol)} "
                    f"({row['percent']}%) for {calendar.month_name[today.month]} {today.year}."
                ),
                severity="danger",
                link_url="/budgets/",
                dedupe_key=f"budget_exceeded:{b.id}:{today.year}-{today.month}",
            )

    # 2. Chitty installments (upcoming, overdue, completed)
    for chitty in Chitty.query.filter_by(user_id=user.id).all():
        if chitty.status == "completed":
            created += _create_notification_if_missing(
                user_id=user.id,
                notif_type="chitty_completed",
                title=f"Chitty completed: {chitty.name}",
                message=f"All {chitty.paid_installments_count} installment(s) recorded.",
                severity="success",
                link_url=f"/chitty/{chitty.id}",
                dedupe_key=f"chitty_completed:{chitty.id}",
            )
            continue
        unpaid = chitty.unpaid_schedule
        overdue = [u for u in unpaid if u["is_overdue"]]
        if overdue:
            first_ov = overdue[0]
            created += _create_notification_if_missing(
                user_id=user.id,
                notif_type="chitty_overdue",
                title=f"Overdue chitty: {chitty.name}",
                message=(
                    f"Installment #{first_ov['installment_number']} was due on "
                    f"{first_ov['due_date'].strftime('%d %b %Y')} "
                    f"({len(overdue)} overdue)."
                ),
                severity="danger",
                link_url=f"/chitty/{chitty.id}",
                dedupe_key=f"chitty_overdue:{chitty.id}:{first_ov['installment_number']}",
            )
        else:
            nxt = chitty.next_unpaid
            if nxt and today <= nxt["due_date"] <= horizon:
                created += _create_notification_if_missing(
                    user_id=user.id,
                    notif_type="chitty_upcoming",
                    title=f"Upcoming chitty: {chitty.name}",
                    message=(
                        f"Installment #{nxt['installment_number']} "
                        f"({format_inr(chitty.monthly_installment_paise, user.currency_symbol)}) "
                        f"is due on {nxt['due_date'].strftime('%d %b %Y')}."
                    ),
                    severity="warning",
                    link_url=f"/chitty/{chitty.id}",
                    dedupe_key=f"chitty_upcoming:{chitty.id}:{nxt['installment_number']}",
                )

    # 3. Loans (upcoming, overdue, completed)
    for loan in Loan.query.filter_by(user_id=user.id).all():
        if loan.status == "completed" or loan.outstanding_paise <= 0:
            created += _create_notification_if_missing(
                user_id=user.id,
                notif_type="loan_completed",
                title=f"Loan completed: {loan.name}",
                message=f"Loan with {loan.counterparty_name} is marked fully settled.",
                severity="success",
                link_url=f"/loans/{loan.id}",
                dedupe_key=f"loan_completed:{loan.id}",
            )
            continue
        nxt = loan.next_emi_date
        if nxt:
            if nxt < today:
                created += _create_notification_if_missing(
                    user_id=user.id,
                    notif_type="loan_overdue",
                    title=f"Overdue loan payment: {loan.name}",
                    message=(
                        f"Payment to/from {loan.counterparty_name} was due on "
                        f"{nxt.strftime('%d %b %Y')}."
                    ),
                    severity="danger",
                    link_url=f"/loans/{loan.id}",
                    dedupe_key=f"loan_overdue:{loan.id}:{nxt.isoformat()}",
                )
            elif today <= nxt <= horizon:
                created += _create_notification_if_missing(
                    user_id=user.id,
                    notif_type="loan_upcoming",
                    title=f"Upcoming loan EMI: {loan.name}",
                    message=(
                        f"Scheduled payment ({format_inr(loan.monthly_emi_paise or loan.outstanding_paise, user.currency_symbol)}) "
                        f"is due on {nxt.strftime('%d %b %Y')}."
                    ),
                    severity="warning",
                    link_url=f"/loans/{loan.id}",
                    dedupe_key=f"loan_upcoming:{loan.id}:{nxt.isoformat()}",
                )

    # 4. Savings goals (upcoming deadline & completed)
    for goal in SavingsGoal.query.filter_by(user_id=user.id).all():
        if goal.status == "completed" or goal.remaining_amount_paise <= 0:
            created += _create_notification_if_missing(
                user_id=user.id,
                notif_type="savings_completed",
                title=f"Savings goal reached: {goal.name}",
                message=f"Target of {format_inr(goal.target_amount_paise, user.currency_symbol)} achieved!",
                severity="success",
                link_url=f"/savings/{goal.id}",
                dedupe_key=f"savings_completed:{goal.id}",
            )
        elif goal.target_date and today <= goal.target_date <= horizon:
            created += _create_notification_if_missing(
                user_id=user.id,
                notif_type="savings_upcoming",
                title=f"Savings deadline soon: {goal.name}",
                message=(
                    f"{format_inr(goal.remaining_amount_paise, user.currency_symbol)} remaining "
                    f"before {goal.target_date.strftime('%d %b %Y')}."
                ),
                severity="info",
                link_url=f"/savings/{goal.id}",
                dedupe_key=f"savings_upcoming:{goal.id}:{goal.target_date.isoformat()}",
            )

    if created:
        db.session.commit()


def build_monthly_series(user_id, months_back=6, ref_date=None):
    """Build monthly income vs expense vs savings labels and rupee arrays."""
    if ref_date is None:
        ref_date = date.today()
    labels = []
    income_data = []
    expense_data = []
    savings_data = []

    start_year = ref_date.year
    start_month = ref_date.month
    for offset in range(months_back - 1, -1, -1):
        total_m = (start_year * 12 + start_month - 1) - offset
        y = total_m // 12
        m = total_m % 12 + 1
        labels.append(f"{calendar.month_abbr[m]} {y}")

        inc = (
            db.session.query(func.coalesce(func.sum(Income.amount_paise), 0))
            .filter(
                Income.user_id == user_id,
                extract("year", Income.date) == y,
                extract("month", Income.date) == m,
            )
            .scalar()
        )
        exp = (
            db.session.query(func.coalesce(func.sum(Expense.amount_paise), 0))
            .filter(
                Expense.user_id == user_id,
                extract("year", Expense.date) == y,
                extract("month", Expense.date) == m,
            )
            .scalar()
        )
        sav = (
            db.session.query(func.coalesce(func.sum(SavingsContribution.amount_paise), 0))
            .filter(
                SavingsContribution.user_id == user_id,
                extract("year", SavingsContribution.date) == y,
                extract("month", SavingsContribution.date) == m,
            )
            .scalar()
        )
        income_data.append(paise_to_rupees_float(inc))
        expense_data.append(paise_to_rupees_float(exp))
        savings_data.append(paise_to_rupees_float(sav))

    return {
        "labels": labels,
        "income": income_data,
        "expenses": expense_data,
        "savings": savings_data,
    }


def build_expense_category_breakdown(user_id, start_date=None, end_date=None):
    """Return list of dicts with category name, amount_paise, and rupee float."""
    q = (
        db.session.query(
            Category.name,
            func.coalesce(func.sum(Expense.amount_paise), 0).label("total"),
        )
        .join(Expense, Expense.category_id == Category.id)
        .filter(Expense.user_id == user_id)
    )
    if start_date:
        q = q.filter(Expense.date >= start_date)
    if end_date:
        q = q.filter(Expense.date <= end_date)
    rows = q.group_by(Category.name).order_by(func.sum(Expense.amount_paise).desc()).all()
    total_all = sum(int(r.total or 0) for r in rows)
    result = []
    for r in rows:
        amt = int(r.total or 0)
        pct = round((amt / total_all) * 100, 1) if total_all > 0 else 0.0
        result.append(
            {
                "category": r.name,
                "amount_paise": amt,
                "amount_rupees": paise_to_rupees_float(amt),
                "percent": pct,
            }
        )
    return result


def make_csv_content(headers, rows):
    """Generate UTF-8 CSV text with BOM for clean Excel compatibility on Windows."""
    buf = io.StringIO()
    buf.write("\ufeff")
    writer = csv.writer(buf)
    writer.writerow(headers)
    for row in rows:
        writer.writerow(row)
    return buf.getvalue()
