from datetime import date, datetime, timezone
from decimal import Decimal
import calendar

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db, login_manager


def utcnow():
    """Return current UTC timestamp (timezone-naive for clean SQLite storage)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def add_months(base_date, months, due_day=None):
    """Return a date offset by `months`, clamping day to the month's length."""
    year = base_date.year + (base_date.month - 1 + months) // 12
    month = (base_date.month - 1 + months) % 12 + 1
    last_day = calendar.monthrange(year, month)[1]
    target_day = due_day if due_day is not None else base_date.day
    day = max(1, min(target_day, last_day))
    return date(year, month, day)


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    currency_symbol = db.Column(db.String(5), nullable=False, default="₹")
    theme_preference = db.Column(db.String(10), nullable=False, default="light")
    reminder_days = db.Column(db.Integer, nullable=False, default=7)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )

    # Relationships
    categories = db.relationship(
        "Category", backref="user", lazy="dynamic", cascade="all, delete-orphan"
    )
    incomes = db.relationship(
        "Income", backref="user", lazy="dynamic", cascade="all, delete-orphan"
    )
    expenses = db.relationship(
        "Expense", backref="user", lazy="dynamic", cascade="all, delete-orphan"
    )
    budgets = db.relationship(
        "Budget", backref="user", lazy="dynamic", cascade="all, delete-orphan"
    )
    savings_goals = db.relationship(
        "SavingsGoal", backref="user", lazy="dynamic", cascade="all, delete-orphan"
    )
    savings_contributions = db.relationship(
        "SavingsContribution",
        backref="user",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )
    chitties = db.relationship(
        "Chitty", backref="user", lazy="dynamic", cascade="all, delete-orphan"
    )
    chitty_installments = db.relationship(
        "ChittyInstallment",
        backref="user",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )
    chitty_auctions = db.relationship(
        "ChittyAuction", backref="user", lazy="dynamic", cascade="all, delete-orphan"
    )
    loans = db.relationship(
        "Loan", backref="user", lazy="dynamic", cascade="all, delete-orphan"
    )
    loan_payments = db.relationship(
        "LoanPayment", backref="user", lazy="dynamic", cascade="all, delete-orphan"
    )
    notifications = db.relationship(
        "Notification", backref="user", lazy="dynamic", cascade="all, delete-orphan"
    )

    def set_password(self, password):
        """Hash and store the user's password securely using Werkzeug."""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        """Verify a plain-text password against the stored hash."""
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f"<User {self.username}>"


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


class Category(db.Model):
    __tablename__ = "categories"
    __table_args__ = (
        db.UniqueConstraint(
            "user_id", "name", "category_type", name="uq_user_category_name_type"
        ),
        db.CheckConstraint(
            "category_type IN ('income', 'expense')", name="ck_category_type"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name = db.Column(db.String(60), nullable=False)
    category_type = db.Column(db.String(10), nullable=False)  # 'income' or 'expense'
    is_default = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    incomes = db.relationship("Income", backref="category", lazy="dynamic")
    expenses = db.relationship("Expense", backref="category", lazy="dynamic")
    budgets = db.relationship("Budget", backref="category", lazy="dynamic")

    @property
    def usage_count(self):
        if self.category_type == "income":
            return self.incomes.count()
        return self.expenses.count() + self.budgets.count()

    def __repr__(self):
        return f"<Category {self.name} ({self.category_type})>"


class Income(db.Model):
    __tablename__ = "incomes"
    __table_args__ = (
        db.CheckConstraint("amount_paise > 0", name="ck_income_positive_amount"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category_id = db.Column(
        db.Integer, db.ForeignKey("categories.id", ondelete="RESTRICT"), nullable=False
    )
    title = db.Column(db.String(120), nullable=False)
    amount_paise = db.Column(db.BigInteger, nullable=False)
    payment_method = db.Column(db.String(30), nullable=False, default="Bank transfer")
    date = db.Column(db.Date, nullable=False, index=True)
    description = db.Column(db.Text, nullable=True)
    # Linked when created automatically for interest received on a lent loan
    loan_payment_id = db.Column(
        db.Integer,
        db.ForeignKey("loan_payments.id", ondelete="CASCADE"),
        nullable=True,
        unique=True,
    )
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )

    @property
    def amount_rupees(self):
        return Decimal(self.amount_paise) / Decimal(100)

    def __repr__(self):
        return f"<Income {self.title} {self.amount_paise}>"


class Expense(db.Model):
    __tablename__ = "expenses"
    __table_args__ = (
        db.CheckConstraint("amount_paise > 0", name="ck_expense_positive_amount"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category_id = db.Column(
        db.Integer, db.ForeignKey("categories.id", ondelete="RESTRICT"), nullable=False
    )
    title = db.Column(db.String(120), nullable=False)
    amount_paise = db.Column(db.BigInteger, nullable=False)
    payment_method = db.Column(db.String(30), nullable=False, default="UPI")
    date = db.Column(db.Date, nullable=False, index=True)
    description = db.Column(db.Text, nullable=True)
    # Linked when created automatically for interest paid on a borrowed loan
    loan_payment_id = db.Column(
        db.Integer,
        db.ForeignKey("loan_payments.id", ondelete="CASCADE"),
        nullable=True,
        unique=True,
    )
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )

    @property
    def amount_rupees(self):
        return Decimal(self.amount_paise) / Decimal(100)

    def __repr__(self):
        return f"<Expense {self.title} {self.amount_paise}>"


class Budget(db.Model):
    __tablename__ = "budgets"
    __table_args__ = (
        db.CheckConstraint("amount_paise > 0", name="ck_budget_positive_amount"),
        db.CheckConstraint("month >= 1 AND month <= 12", name="ck_budget_valid_month"),
        db.UniqueConstraint(
            "user_id", "category_id", "month", "year", name="uq_user_budget_cat_month_year"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # NULL category_id represents the overall monthly budget
    category_id = db.Column(
        db.Integer, db.ForeignKey("categories.id", ondelete="RESTRICT"), nullable=True
    )
    month = db.Column(db.Integer, nullable=False)
    year = db.Column(db.Integer, nullable=False)
    amount_paise = db.Column(db.BigInteger, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )

    @property
    def is_overall(self):
        return self.category_id is None

    @property
    def label(self):
        return "Overall Monthly Budget" if self.category_id is None else self.category.name

    @property
    def month_name(self):
        return calendar.month_name[self.month]

    def __repr__(self):
        return f"<Budget {self.month}/{self.year} cat={self.category_id}>"


class SavingsGoal(db.Model):
    __tablename__ = "savings_goals"
    __table_args__ = (
        db.CheckConstraint("target_amount_paise > 0", name="ck_goal_positive_target"),
        db.CheckConstraint("status IN ('active', 'completed')", name="ck_goal_status"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name = db.Column(db.String(100), nullable=False)
    target_amount_paise = db.Column(db.BigInteger, nullable=False)
    target_date = db.Column(db.Date, nullable=True)
    description = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(15), nullable=False, default="active")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )

    contributions = db.relationship(
        "SavingsContribution",
        backref="goal",
        lazy="dynamic",
        cascade="all, delete-orphan",
        order_by="SavingsContribution.date.desc()",
    )

    @property
    def saved_amount_paise(self):
        total = (
            db.session.query(db.func.coalesce(db.func.sum(SavingsContribution.amount_paise), 0))
            .filter(SavingsContribution.goal_id == self.id)
            .scalar()
        )
        return int(total or 0)

    @property
    def remaining_amount_paise(self):
        return max(0, self.target_amount_paise - self.saved_amount_paise)

    @property
    def completion_percent(self):
        if self.target_amount_paise <= 0:
            return 0.0
        pct = (self.saved_amount_paise / self.target_amount_paise) * 100
        return round(min(100.0, pct), 1)

    def __repr__(self):
        return f"<SavingsGoal {self.name}>"


class SavingsContribution(db.Model):
    __tablename__ = "savings_contributions"
    __table_args__ = (
        db.CheckConstraint("amount_paise > 0", name="ck_savings_contrib_positive"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    goal_id = db.Column(
        db.Integer, db.ForeignKey("savings_goals.id", ondelete="CASCADE"), nullable=False, index=True
    )
    amount_paise = db.Column(db.BigInteger, nullable=False)
    payment_method = db.Column(db.String(30), nullable=False, default="Bank transfer")
    date = db.Column(db.Date, nullable=False, index=True)
    note = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    def __repr__(self):
        return f"<SavingsContribution goal={self.goal_id} {self.amount_paise}>"


class Chitty(db.Model):
    __tablename__ = "chitties"
    __table_args__ = (
        db.CheckConstraint("total_amount_paise > 0", name="ck_chitty_total_positive"),
        db.CheckConstraint(
            "monthly_installment_paise > 0", name="ck_chitty_installment_positive"
        ),
        db.CheckConstraint("total_installments > 0", name="ck_chitty_count_positive"),
        db.CheckConstraint("due_day >= 1 AND due_day <= 31", name="ck_chitty_due_day"),
        db.CheckConstraint("status IN ('active', 'completed')", name="ck_chitty_status"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name = db.Column(db.String(120), nullable=False)
    company = db.Column(db.String(120), nullable=False)
    chitty_number = db.Column(db.String(60), nullable=True)
    total_amount_paise = db.Column(db.BigInteger, nullable=False)
    monthly_installment_paise = db.Column(db.BigInteger, nullable=False)
    total_installments = db.Column(db.Integer, nullable=False)
    start_date = db.Column(db.Date, nullable=False)
    due_day = db.Column(db.Integer, nullable=False, default=10)
    description = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(15), nullable=False, default="active")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )

    installments = db.relationship(
        "ChittyInstallment",
        backref="chitty",
        lazy="dynamic",
        cascade="all, delete-orphan",
        order_by="ChittyInstallment.installment_number.asc()",
    )
    auctions = db.relationship(
        "ChittyAuction",
        backref="chitty",
        lazy="dynamic",
        cascade="all, delete-orphan",
        order_by="ChittyAuction.auction_date.desc()",
    )

    def get_installment_due_date(self, installment_number):
        """Return scheduled due date for a 1-indexed installment number."""
        return add_months(self.start_date, installment_number - 1, due_day=self.due_day)

    @property
    def paid_numbers(self):
        return {inst.installment_number for inst in self.installments.all()}

    @property
    def paid_installments_count(self):
        return self.installments.count()

    @property
    def remaining_installments_count(self):
        return max(0, self.total_installments - self.paid_installments_count)

    @property
    def total_paid_paise(self):
        total = (
            db.session.query(db.func.coalesce(db.func.sum(ChittyInstallment.paid_amount_paise), 0))
            .filter(ChittyInstallment.chitty_id == self.id)
            .scalar()
        )
        return int(total or 0)

    @property
    def total_dividend_paise(self):
        inst_div = (
            db.session.query(db.func.coalesce(db.func.sum(ChittyInstallment.dividend_paise), 0))
            .filter(ChittyInstallment.chitty_id == self.id)
            .scalar()
        )
        return int(inst_div or 0)

    @property
    def total_prize_received_paise(self):
        prize = (
            db.session.query(db.func.coalesce(db.func.sum(ChittyAuction.prize_amount_paise), 0))
            .filter(
                ChittyAuction.chitty_id == self.id,
                ChittyAuction.prize_received_date.isnot(None),
            )
            .scalar()
        )
        return int(prize or 0)

    @property
    def completion_percent(self):
        if self.total_installments <= 0:
            return 0.0
        pct = (self.paid_installments_count / self.total_installments) * 100
        return round(min(100.0, pct), 1)

    @property
    def unpaid_schedule(self):
        """Return list of dicts for unpaid installments with due date and overdue flag."""
        paid = self.paid_numbers
        today = date.today()
        unpaid = []
        for num in range(1, self.total_installments + 1):
            if num not in paid:
                due = self.get_installment_due_date(num)
                unpaid.append(
                    {
                        "installment_number": num,
                        "due_date": due,
                        "is_overdue": self.status == "active" and due < today,
                        "standard_amount_paise": self.monthly_installment_paise,
                    }
                )
        return unpaid

    @property
    def next_unpaid(self):
        schedule = self.unpaid_schedule
        return schedule[0] if schedule else None

    @property
    def overdue_installments(self):
        return [item for item in self.unpaid_schedule if item["is_overdue"]]

    @property
    def next_due_date(self):
        nxt = self.next_unpaid
        return nxt["due_date"] if nxt else None

    def __repr__(self):
        return f"<Chitty {self.name}>"


class ChittyInstallment(db.Model):
    __tablename__ = "chitty_installments"
    __table_args__ = (
        db.UniqueConstraint(
            "chitty_id", "installment_number", name="uq_chitty_installment_number"
        ),
        db.CheckConstraint("installment_number > 0", name="ck_chitty_inst_num_pos"),
        db.CheckConstraint("paid_amount_paise >= 0", name="ck_chitty_paid_nonneg"),
        db.CheckConstraint("dividend_paise >= 0", name="ck_chitty_div_nonneg"),
        db.CheckConstraint("auction_discount_paise >= 0", name="ck_chitty_disc_nonneg"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    chitty_id = db.Column(
        db.Integer, db.ForeignKey("chitties.id", ondelete="CASCADE"), nullable=False, index=True
    )
    installment_number = db.Column(db.Integer, nullable=False)
    due_date = db.Column(db.Date, nullable=False)
    standard_amount_paise = db.Column(db.BigInteger, nullable=False)
    dividend_paise = db.Column(db.BigInteger, nullable=False, default=0)
    auction_discount_paise = db.Column(db.BigInteger, nullable=False, default=0)
    paid_amount_paise = db.Column(db.BigInteger, nullable=False)
    payment_date = db.Column(db.Date, nullable=False, index=True)
    payment_method = db.Column(db.String(30), nullable=False, default="UPI")
    note = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    def __repr__(self):
        return f"<ChittyInstallment chitty={self.chitty_id} #{self.installment_number}>"


class ChittyAuction(db.Model):
    __tablename__ = "chitty_auctions"
    __table_args__ = (
        db.CheckConstraint("auction_discount_paise >= 0", name="ck_auction_disc_nonneg"),
        db.CheckConstraint("dividend_paise >= 0", name="ck_auction_div_nonneg"),
        db.CheckConstraint("prize_amount_paise >= 0", name="ck_auction_prize_nonneg"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    chitty_id = db.Column(
        db.Integer, db.ForeignKey("chitties.id", ondelete="CASCADE"), nullable=False, index=True
    )
    auction_date = db.Column(db.Date, nullable=False, index=True)
    installment_number = db.Column(db.Integer, nullable=True)
    auction_discount_paise = db.Column(db.BigInteger, nullable=False, default=0)
    dividend_paise = db.Column(db.BigInteger, nullable=False, default=0)
    prize_amount_paise = db.Column(db.BigInteger, nullable=False, default=0)
    prize_received_date = db.Column(db.Date, nullable=True)
    note = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    def __repr__(self):
        return f"<ChittyAuction chitty={self.chitty_id} {self.auction_date}>"


class Loan(db.Model):
    __tablename__ = "loans"
    __table_args__ = (
        db.CheckConstraint("loan_type IN ('borrowed', 'lent')", name="ck_loan_type"),
        db.CheckConstraint("principal_paise > 0", name="ck_loan_principal_positive"),
        db.CheckConstraint(
            "total_repayment_paise > 0", name="ck_loan_total_repay_positive"
        ),
        db.CheckConstraint("interest_type IN ('none', 'simple')", name="ck_loan_int_type"),
        db.CheckConstraint("status IN ('active', 'completed')", name="ck_loan_status"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name = db.Column(db.String(120), nullable=False)
    loan_type = db.Column(db.String(15), nullable=False)  # 'borrowed' or 'lent'
    counterparty_name = db.Column(db.String(120), nullable=False)
    principal_paise = db.Column(db.BigInteger, nullable=False)
    interest_rate = db.Column(db.Numeric(5, 2), nullable=True)
    interest_type = db.Column(db.String(15), nullable=False, default="none")
    total_repayment_paise = db.Column(db.BigInteger, nullable=False)
    monthly_emi_paise = db.Column(db.BigInteger, nullable=True)
    start_date = db.Column(db.Date, nullable=False)
    due_date = db.Column(db.Date, nullable=True)
    payment_due_day = db.Column(db.Integer, nullable=True)
    description = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(15), nullable=False, default="active")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )

    payments = db.relationship(
        "LoanPayment",
        backref="loan",
        lazy="dynamic",
        cascade="all, delete-orphan",
        order_by="LoanPayment.payment_date.desc()",
    )

    @property
    def principal_paid_paise(self):
        val = (
            db.session.query(db.func.coalesce(db.func.sum(LoanPayment.principal_paise), 0))
            .filter(LoanPayment.loan_id == self.id)
            .scalar()
        )
        return int(val or 0)

    @property
    def interest_paid_paise(self):
        val = (
            db.session.query(db.func.coalesce(db.func.sum(LoanPayment.interest_paise), 0))
            .filter(LoanPayment.loan_id == self.id)
            .scalar()
        )
        return int(val or 0)

    @property
    def total_repaid_paise(self):
        return self.principal_paid_paise + self.interest_paid_paise

    @property
    def outstanding_paise(self):
        return max(0, self.total_repayment_paise - self.total_repaid_paise)

    @property
    def principal_outstanding_paise(self):
        return max(0, self.principal_paise - self.principal_paid_paise)

    @property
    def completion_percent(self):
        if self.total_repayment_paise <= 0:
            return 0.0
        pct = (self.total_repaid_paise / self.total_repayment_paise) * 100
        return round(min(100.0, pct), 1)

    @property
    def next_emi_date(self):
        """Return next upcoming/overdue EMI date for active EMI loans, or due_date."""
        if self.status != "active" or self.outstanding_paise <= 0:
            return None
        if not self.payment_due_day:
            return self.due_date
        # Count months covered by payments if EMI schedule exists, otherwise anchor to start_date
        today = date.today()
        # First check if a payment was already recorded in the current month
        paid_this_month = (
            self.payments.filter(
                db.extract("year", LoanPayment.payment_date) == today.year,
                db.extract("month", LoanPayment.payment_date) == today.month,
            ).count()
            > 0
        )
        if paid_this_month:
            next_month = add_months(date(today.year, today.month, 1), 1, self.payment_due_day)
            return next_month
        candidate = add_months(date(today.year, today.month, 1), 0, self.payment_due_day)
        if candidate < self.start_date:
            return add_months(self.start_date, 1, self.payment_due_day)
        return candidate

    @property
    def is_overdue(self):
        if self.status != "active" or self.outstanding_paise <= 0:
            return False
        today = date.today()
        if self.due_date and self.due_date < today:
            return True
        nxt = self.next_emi_date
        return bool(nxt and nxt < today)

    def __repr__(self):
        return f"<Loan {self.name} ({self.loan_type})>"


class LoanPayment(db.Model):
    __tablename__ = "loan_payments"
    __table_args__ = (
        db.CheckConstraint("principal_paise >= 0", name="ck_loan_pay_prin_nonneg"),
        db.CheckConstraint("interest_paise >= 0", name="ck_loan_pay_int_nonneg"),
        db.CheckConstraint(
            "(principal_paise + interest_paise) > 0", name="ck_loan_pay_total_pos"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    loan_id = db.Column(
        db.Integer, db.ForeignKey("loans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    payment_date = db.Column(db.Date, nullable=False, index=True)
    principal_paise = db.Column(db.BigInteger, nullable=False, default=0)
    interest_paise = db.Column(db.BigInteger, nullable=False, default=0)
    payment_method = db.Column(db.String(30), nullable=False, default="Bank transfer")
    note = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    linked_income = db.relationship(
        "Income",
        uselist=False,
        backref="linked_loan_payment",
        cascade="all, delete-orphan",
    )
    linked_expense = db.relationship(
        "Expense",
        uselist=False,
        backref="linked_loan_payment",
        cascade="all, delete-orphan",
    )

    @property
    def total_paise(self):
        return int(self.principal_paise) + int(self.interest_paise)

    def __repr__(self):
        return f"<LoanPayment loan={self.loan_id} total={self.total_paise}>"


class Notification(db.Model):
    __tablename__ = "notifications"
    __table_args__ = (
        db.UniqueConstraint("user_id", "dedupe_key", name="uq_user_notif_dedupe"),
        db.CheckConstraint(
            "severity IN ('info', 'warning', 'danger', 'success')",
            name="ck_notif_severity",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    notif_type = db.Column(db.String(40), nullable=False)
    title = db.Column(db.String(140), nullable=False)
    message = db.Column(db.Text, nullable=False)
    severity = db.Column(db.String(15), nullable=False, default="info")
    link_url = db.Column(db.String(255), nullable=True)
    dedupe_key = db.Column(db.String(160), nullable=False)
    is_read = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    def __repr__(self):
        return f"<Notification {self.title}>"
