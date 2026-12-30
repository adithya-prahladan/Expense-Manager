from datetime import date

from app.models import Budget, Category, Expense, Income
from app.utils import calculate_user_summary, get_budget_status_rows
from tests.conftest import login_as


def test_income_expense_and_balance_calculation(client, app, auth_user):
    login_as(client, "alice@example.com", "Secret123")
    with app.app_context():
        inc_cat = Category.query.filter_by(user_id=auth_user.id, category_type="income", name="Salary").first()
        exp_cat = Category.query.filter_by(user_id=auth_user.id, category_type="expense", name="Food").first()
        inc_cat_id, exp_cat_id = inc_cat.id, exp_cat.id

    today_str = date.today().isoformat()
    r1 = client.post(
        "/income/",
        data={
            "title": "Salary",
            "amount": "50000.00",
            "category_id": inc_cat_id,
            "payment_method": "Bank transfer",
            "date": today_str,
            "description": "Monthly pay",
        },
        follow_redirects=True,
    )
    assert r1.status_code == 200

    r2 = client.post(
        "/expenses/",
        data={
            "title": "Lunch",
            "amount": "6500.50",
            "category_id": exp_cat_id,
            "payment_method": "UPI",
            "date": today_str,
            "description": "Food expenses",
        },
        follow_redirects=True,
    )
    assert r2.status_code == 200

    with app.app_context():
        assert Income.query.filter_by(user_id=auth_user.id).count() == 1
        assert Expense.query.filter_by(user_id=auth_user.id).count() == 1
        summary = calculate_user_summary(auth_user.id)
        assert summary["total_income"] == 5000000
        assert summary["total_expenses"] == 650050
        assert summary["available_balance"] == 4349950


def test_budget_calculation_and_duplicate_prevention(client, app, auth_user):
    login_as(client, "alice@example.com", "Secret123")
    today = date.today()
    with app.app_context():
        food = Category.query.filter_by(user_id=auth_user.id, category_type="expense", name="Food").first()
        food_id = food.id

    # Add ₹6,500 expense
    client.post(
        "/expenses/",
        data={
            "title": "Groceries and food",
            "amount": "6500.00",
            "category_id": food_id,
            "payment_method": "UPI",
            "date": today.isoformat(),
        },
        follow_redirects=True,
    )
    # Create ₹10,000 overall monthly budget
    client.post(
        "/budgets/",
        data={"category_id": 0, "month": today.month, "year": today.year, "amount": "10000.00"},
        follow_redirects=True,
    )
    # Attempt duplicate overall monthly budget
    dup = client.post(
        "/budgets/",
        data={"category_id": 0, "month": today.month, "year": today.year, "amount": "12000.00"},
        follow_redirects=True,
    )
    assert b"already exists" in dup.data

    with app.app_context():
        assert Budget.query.filter_by(user_id=auth_user.id).count() == 1
        rows = get_budget_status_rows(auth_user.id, today.month, today.year)
        assert len(rows) == 1
        assert rows[0]["limit_paise"] == 1000000
        assert rows[0]["spent_paise"] == 650000
        assert rows[0]["remaining_paise"] == 350000
        assert rows[0]["percent"] == 65.0


def test_user_data_isolation(client, app, auth_user, second_user):
    # Alice creates an income record
    login_as(client, "alice@example.com", "Secret123")
    with app.app_context():
        inc_cat = Category.query.filter_by(user_id=auth_user.id, category_type="income").first()
        inc_cat_id = inc_cat.id
    client.post(
        "/income/",
        data={
            "title": "Alice Secret Salary",
            "amount": "90000.00",
            "category_id": inc_cat_id,
            "payment_method": "Bank transfer",
            "date": date.today().isoformat(),
        },
        follow_redirects=True,
    )
    with app.app_context():
        alice_inc_id = Income.query.filter_by(user_id=auth_user.id).first().id

    client.post("/auth/logout", follow_redirects=True)

    # Bob logs in and tries to view/edit/delete Alice's income
    login_as(client, "bob@example.com", "BobPass123")
    list_resp = client.get("/income/")
    assert b"Alice Secret Salary" not in list_resp.data

    edit_resp = client.get(f"/income/{alice_inc_id}/edit")
    assert edit_resp.status_code == 404

    del_resp = client.post(f"/income/{alice_inc_id}/delete")
    assert del_resp.status_code == 404

    with app.app_context():
        assert Income.query.filter_by(id=alice_inc_id).first() is not None
