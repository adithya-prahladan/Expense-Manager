from datetime import date

from app.models import Category, Chitty, Expense, Income, Loan, SavingsGoal
from app.utils import calculate_user_summary
from tests.conftest import login_as


def test_savings_transfer_does_not_count_as_expense(client, app, auth_user):
    login_as(client, "alice@example.com", "Secret123")
    today_str = date.today().isoformat()
    with app.app_context():
        inc_cat_id = Category.query.filter_by(user_id=auth_user.id, name="Salary").first().id

    # Income ₹50,000
    client.post(
        "/income/",
        data={
            "title": "Salary",
            "amount": "50000",
            "category_id": inc_cat_id,
            "payment_method": "Bank transfer",
            "date": today_str,
        },
    )
    # Create goal ₹20,000
    client.post(
        "/savings/",
        data={
            "name": "Laptop",
            "target_amount": "20000",
            "status": "active",
        },
    )
    with app.app_context():
        goal_id = SavingsGoal.query.filter_by(user_id=auth_user.id).first().id

    # Contribute ₹10,000
    client.post(
        f"/savings/{goal_id}",
        data={"amount": "10000", "payment_method": "UPI", "date": today_str},
    )
    with app.app_context():
        summary = calculate_user_summary(auth_user.id)
        assert summary["total_income"] == 5000000
        assert summary["total_expenses"] == 0
        assert summary["total_savings"] == 1000000
        assert summary["available_balance"] == 4000000


def test_chitty_payment_and_prize_cash_flow(client, app, auth_user):
    login_as(client, "alice@example.com", "Secret123")
    today_str = date.today().isoformat()

    client.post(
        "/chitty/",
        data={
            "name": "Test Chitty",
            "company": "KSFE",
            "total_amount": "100000",
            "monthly_installment": "2500",
            "total_installments": 40,
            "start_date": today_str,
            "due_day": 10,
            "status": "active",
        },
    )
    with app.app_context():
        chitty = Chitty.query.filter_by(user_id=auth_user.id).first()
        chitty_id = chitty.id

    # Pay installment #1 with dividend 300 => paid 2200
    client.post(
        f"/chitty/{chitty_id}/installments/add",
        data={
            "installment_number": 1,
            "standard_amount": "2500",
            "dividend": "300",
            "auction_discount": "0",
            "paid_amount": "2200",
            "payment_date": today_str,
            "payment_method": "UPI",
        },
    )
    # Record prize ₹85,000
    client.post(
        f"/chitty/{chitty_id}/auctions/add",
        data={
            "auction_date": today_str,
            "auction_discount": "15000",
            "dividend": "300",
            "prize_amount": "85000",
            "prize_received_date": today_str,
        },
    )
    with app.app_context():
        chitty = Chitty.query.filter_by(id=chitty_id).first()
        assert chitty.paid_installments_count == 1
        assert chitty.remaining_installments_count == 39
        assert chitty.total_paid_paise == 220000
        assert chitty.total_dividend_paise == 30000
        assert chitty.total_prize_received_paise == 8500000
        summary = calculate_user_summary(auth_user.id)
        assert summary["total_expenses"] == 0
        assert summary["total_income"] == 0
        assert summary["available_balance"] == 8500000 - 220000


def test_loan_outstanding_and_interest_separation(client, app, auth_user):
    login_as(client, "alice@example.com", "Secret123")
    today_str = date.today().isoformat()

    # Borrowed loan: Principal 50,000, Total repayment 55,000
    client.post(
        "/loans/",
        data={
            "name": "Bike Loan",
            "loan_type": "borrowed",
            "counterparty_name": "Federal Bank",
            "principal": "50000",
            "total_repayment": "55000",
            "monthly_emi": "5000",
            "interest_type": "simple",
            "interest_rate": "10",
            "start_date": today_str,
            "status": "active",
        },
    )
    with app.app_context():
        loan_id = Loan.query.filter_by(user_id=auth_user.id).first().id

    # Repay: ₹18,000 principal + ₹2,000 interest = ₹20,000 total repaid
    client.post(
        f"/loans/{loan_id}",
        data={
            "payment_date": today_str,
            "principal_amount": "18000",
            "interest_amount": "2000",
            "payment_method": "Bank transfer",
        },
    )
    with app.app_context():
        loan = Loan.query.filter_by(id=loan_id).first()
        assert loan.total_repaid_paise == 2000000
        assert loan.outstanding_paise == 3500000
        # Interest linked once as Expense
        assert Expense.query.filter_by(user_id=auth_user.id).count() == 1
        assert Income.query.filter_by(user_id=auth_user.id).count() == 0
        summary = calculate_user_summary(auth_user.id)
        assert summary["total_expenses"] == 200000
        # Available balance = +50,000 borrowed - 18,000 principal repaid - 2,000 interest expense = 30,000
        assert summary["available_balance"] == 3000000
        assert summary["pending_borrowed"] == 3500000


def test_reports_and_csv_exports(client, app, auth_user):
    login_as(client, "alice@example.com", "Secret123")
    for route in ["/reports/", "/reports/print", "/reports/export/summary", "/reports/export/transactions", "/reports/export/chitty", "/reports/export/loans", "/reports/export/income", "/reports/export/expenses"]:
        resp = client.get(route)
        assert resp.status_code == 200
