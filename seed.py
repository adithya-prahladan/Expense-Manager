"""Optional demo data generator for Smart Personal Expense Manager.

Usage:
    python seed.py

This script creates a demo user ("demo@smartledger.local" / "Demo@1234")
with realistic Indian/Kerala finance sample records. It will NOT overwrite
or delete any existing user data.
"""

from datetime import date, timedelta
from decimal import Decimal

from app import create_app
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
    SavingsContribution,
    SavingsGoal,
    User,
    add_months,
)
from app.utils import (
    seed_default_categories,
    sync_loan_payment_interest_record,
    sync_notifications_for_user,
    to_paise,
)

DEMO_USERNAME = "demo_user"
DEMO_EMAIL = "demo@smartledger.local"
DEMO_PASSWORD = "Demo@1234"


def run_seed():
    app = create_app()
    with app.app_context():
        db.create_all()

        existing = User.query.filter_by(email=DEMO_EMAIL).first()
        if existing:
            print(f"Demo user '{DEMO_EMAIL}' already exists. Skipping seed to preserve existing data.")
            return

        user = User(username=DEMO_USERNAME, email=DEMO_EMAIL, reminder_days=10)
        user.set_password(DEMO_PASSWORD)
        db.session.add(user)
        db.session.commit()

        seed_default_categories(user)
        cats = {
            (c.name, c.category_type): c
            for c in Category.query.filter_by(user_id=user.id).all()
        }

        today = date.today()
        prev_month = add_months(date(today.year, today.month, 1), -1, 1)
        two_months_ago = add_months(date(today.year, today.month, 1), -2, 1)

        # 1. Sample Income (3 months)
        income_rows = [
            ("Monthly Salary", "Salary", 65000, "Bank transfer", two_months_ago.replace(day=1), "Tech company salary"),
            ("Monthly Salary", "Salary", 65000, "Bank transfer", prev_month.replace(day=1), "Tech company salary"),
            ("Freelance Web Project", "Freelance", 15000, "UPI", prev_month.replace(day=18), "College portal UI work"),
            ("Monthly Salary", "Salary", 68000, "Bank transfer", date(today.year, today.month, 1), "Revised monthly salary"),
            ("Birthday Gift", "Gift", 5000, "Cash", date(today.year, today.month, min(today.day, 5)), "From family"),
        ]
        for title, cat_name, amt, method, dt, desc in income_rows:
            db.session.add(
                Income(
                    user_id=user.id,
                    category_id=cats[(cat_name, "income")].id,
                    title=title,
                    amount_paise=to_paise(amt),
                    payment_method=method,
                    date=dt,
                    description=desc,
                )
            )

        # 2. Sample Expenses (3 months)
        expense_rows = [
            ("House Rent", "Rent", 12000, "Bank transfer", two_months_ago.replace(day=5), "2BHK Kochi"),
            ("Groceries", "Groceries", 4500, "UPI", two_months_ago.replace(day=12), "Supermarket"),
            ("House Rent", "Rent", 12000, "Bank transfer", prev_month.replace(day=5), "2BHK Kochi"),
            ("Electricity Bill", "Electricity and bills", 1850, "UPI", prev_month.replace(day=11), "KSEB bi-monthly"),
            ("Dining Out", "Food", 2400, "Credit card", prev_month.replace(day=16), "Weekend dinner"),
            ("Fuel & Commute", "Travel", 3100, "UPI", prev_month.replace(day=21), "Metro and petrol"),
            ("House Rent", "Rent", 12000, "Bank transfer", date(today.year, today.month, 2), "2BHK Kochi"),
            ("Monthly Groceries", "Groceries", 5200, "UPI", date(today.year, today.month, min(today.day, 6)), "Fresh vegetables & rice"),
            ("Online Course", "Education", 3500, "Debit card", date(today.year, today.month, min(today.day, 7)), "Python Flask course"),
            ("Restaurant Lunch", "Food", 1650, "UPI", date(today.year, today.month, min(today.day, 8)), "Team lunch"),
            ("Mobile Recharge", "Mobile recharge", 399, "UPI", date(today.year, today.month, min(today.day, 9)), "Prepaid pack"),
        ]
        for title, cat_name, amt, method, dt, desc in expense_rows:
            db.session.add(
                Expense(
                    user_id=user.id,
                    category_id=cats[(cat_name, "expense")].id,
                    title=title,
                    amount_paise=to_paise(amt),
                    payment_method=method,
                    date=dt,
                    description=desc,
                )
            )

        # 3. Budgets (current month overall + category budgets, including one near/over limit)
        db.session.add(
            Budget(
                user_id=user.id,
                category_id=None,
                month=today.month,
                year=today.year,
                amount_paise=to_paise(32000),
            )
        )
        db.session.add(
            Budget(
                user_id=user.id,
                category_id=cats[("Food", "expense")].id,
                month=today.month,
                year=today.year,
                amount_paise=to_paise(1500),  # Intentionally exceeded by ₹1,650 to demonstrate alert
            )
        )
        db.session.add(
            Budget(
                user_id=user.id,
                category_id=cats[("Groceries", "expense")].id,
                month=today.month,
                year=today.year,
                amount_paise=to_paise(6000),
            )
        )

        # 4. Savings Goals & Contributions
        g_laptop = SavingsGoal(
            user_id=user.id,
            name="Laptop Purchase",
            target_amount_paise=to_paise(60000),
            target_date=today + timedelta(days=90),
            description="Upgrading for MCA final project & development",
            status="active",
        )
        g_emergency = SavingsGoal(
            user_id=user.id,
            name="Emergency Fund",
            target_amount_paise=to_paise(50000),
            target_date=today + timedelta(days=5),  # Triggers upcoming deadline reminder
            description="6 months buffer fund",
            status="active",
        )
        db.session.add_all([g_laptop, g_emergency])
        db.session.flush()

        db.session.add_all(
            [
                SavingsContribution(
                    user_id=user.id,
                    goal_id=g_laptop.id,
                    amount_paise=to_paise(15000),
                    payment_method="Bank transfer",
                    date=prev_month.replace(day=10),
                    note="Initial laptop deposit",
                ),
                SavingsContribution(
                    user_id=user.id,
                    goal_id=g_laptop.id,
                    amount_paise=to_paise(10000),
                    payment_method="UPI",
                    date=today,
                    note="Monthly savings transfer",
                ),
                SavingsContribution(
                    user_id=user.id,
                    goal_id=g_emergency.id,
                    amount_paise=to_paise(20000),
                    payment_method="Bank transfer",
                    date=two_months_ago.replace(day=20),
                    note="Reserve transfer",
                ),
            ]
        )

        # 5. Kerala Chitty + Installments + Auction
        chitty_start = add_months(date(today.year, today.month, 1), -4, 10)
        chitty = Chitty(
            user_id=user.id,
            name="KSFE Gold Chitty",
            company="KSFE Ernakulam",
            chitty_number="KSFE-2026-44",
            total_amount_paise=to_paise(100000),
            monthly_installment_paise=to_paise(2500),
            total_installments=40,
            start_date=chitty_start,
            due_day=min(28, today.day + 3 if today.day <= 25 else 5),
            status="active",
            description="Monthly sala Rs. 2,500 x 40 months",
        )
        db.session.add(chitty)
        db.session.flush()

        for num in (1, 2, 3):
            due_dt = chitty.get_installment_due_date(num)
            dividend = 0 if num == 1 else (250 if num == 2 else 300)
            paid = 2500 - dividend
            db.session.add(
                ChittyInstallment(
                    user_id=user.id,
                    chitty_id=chitty.id,
                    installment_number=num,
                    due_date=due_dt,
                    standard_amount_paise=to_paise(2500),
                    dividend_paise=to_paise(dividend),
                    auction_discount_paise=0,
                    paid_amount_paise=to_paise(paid),
                    payment_date=due_dt,
                    payment_method="UPI",
                    note=f"Installment #{num} receipt",
                )
            )
        db.session.add(
            ChittyAuction(
                user_id=user.id,
                chitty_id=chitty.id,
                auction_date=prev_month.replace(day=12),
                installment_number=3,
                auction_discount_paise=to_paise(12000),
                dividend_paise=to_paise(300),
                prize_amount_paise=0,
                note="Auction discount shared among members",
            )
        )

        # 6. Borrowed Loan & Lent Loan + Repayments (with separated principal & interest)
        borrowed_loan = Loan(
            user_id=user.id,
            name="Personal Bike Loan",
            loan_type="borrowed",
            counterparty_name="Federal Bank",
            principal_paise=to_paise(50000),
            interest_rate=Decimal("10.00"),
            interest_type="simple",
            total_repayment_paise=to_paise(55000),
            monthly_emi_paise=to_paise(5000),
            start_date=two_months_ago.replace(day=5),
            due_date=add_months(today, 9, 5),
            payment_due_day=min(28, today.day + 4 if today.day <= 24 else 4),
            status="active",
            description="Two-wheeler loan",
        )
        lent_loan = Loan(
            user_id=user.id,
            name="Friend Support Loan",
            loan_type="lent",
            counterparty_name="Arun Nair",
            principal_paise=to_paise(12000),
            interest_rate=Decimal("0.00"),
            interest_type="none",
            total_repayment_paise=to_paise(12000),
            monthly_emi_paise=None,
            start_date=prev_month.replace(day=3),
            due_date=today + timedelta(days=45),
            payment_due_day=None,
            status="active",
            description="Interest-free personal lending",
        )
        db.session.add_all([borrowed_loan, lent_loan])
        db.session.flush()

        lp1 = LoanPayment(
            user_id=user.id,
            loan_id=borrowed_loan.id,
            payment_date=prev_month.replace(day=6),
            principal_paise=to_paise(4500),
            interest_paise=to_paise(500),
            payment_method="Bank transfer",
            note="First EMI (principal + interest)",
        )
        lp2 = LoanPayment(
            user_id=user.id,
            loan_id=lent_loan.id,
            payment_date=today,
            principal_paise=to_paise(4000),
            interest_paise=0,
            payment_method="UPI",
            note="Partial repayment received",
        )
        db.session.add_all([lp1, lp2])
        db.session.flush()
        sync_loan_payment_interest_record(lp1)
        sync_loan_payment_interest_record(lp2)

        db.session.commit()
        sync_notifications_for_user(user)
        print("Demo data created successfully!")
        print(f"Login Email: {DEMO_EMAIL}")
        print(f"Login Password: {DEMO_PASSWORD}")


if __name__ == "__main__":
    run_seed()
