from datetime import date
from flask_wtf import FlaskForm
from wtforms import (
    BooleanField,
    DateField,
    DecimalField,
    IntegerField,
    PasswordField,
    SelectField,
    StringField,
    SubmitField,
    TextAreaField,
)
from wtforms.validators import (
    DataRequired,
    EqualTo,
    Length,
    NumberRange,
    Optional,
    Regexp,
    ValidationError,
)

from app.utils import MONTH_CHOICES, PAYMENT_METHODS

EMAIL_REGEX = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


def _validate_positive_decimal(form, field):
    if field.data is None or field.data <= 0:
        raise ValidationError("Amount must be greater than zero.")


def _validate_non_negative_decimal(form, field):
    if field.data is not None and field.data < 0:
        raise ValidationError("Amount cannot be negative.")


class RegisterForm(FlaskForm):
    username = StringField(
        "Username",
        validators=[
            DataRequired(),
            Length(min=3, max=40),
            Regexp(
                r"^[A-Za-z0-9_.-]+$",
                message="Username may only contain letters, numbers, dots, underscores, and hyphens.",
            ),
        ],
    )
    email = StringField(
        "Email Address",
        validators=[
            DataRequired(),
            Regexp(EMAIL_REGEX, message="Please enter a valid email address."),
            Length(max=120),
        ],
    )
    password = PasswordField(
        "Password",
        validators=[DataRequired(), Length(min=6, max=100)],
    )
    confirm_password = PasswordField(
        "Confirm Password",
        validators=[
            DataRequired(),
            EqualTo("password", message="Passwords must match."),
        ],
    )
    submit = SubmitField("Create Account")


class LoginForm(FlaskForm):
    email_or_username = StringField(
        "Email or Username",
        validators=[DataRequired(), Length(max=120)],
    )
    password = PasswordField("Password", validators=[DataRequired()])
    remember = BooleanField("Remember me")
    submit = SubmitField("Sign In")


class ProfileForm(FlaskForm):
    username = StringField(
        "Username",
        validators=[
            DataRequired(),
            Length(min=3, max=40),
            Regexp(
                r"^[A-Za-z0-9_.-]+$",
                message="Username may only contain letters, numbers, dots, underscores, and hyphens.",
            ),
        ],
    )
    email = StringField(
        "Email Address",
        validators=[
            DataRequired(),
            Regexp(EMAIL_REGEX, message="Please enter a valid email address."),
            Length(max=120),
        ],
    )
    submit = SubmitField("Update Profile")


class ChangePasswordForm(FlaskForm):
    current_password = PasswordField(
        "Current Password", validators=[DataRequired()]
    )
    new_password = PasswordField(
        "New Password", validators=[DataRequired(), Length(min=6, max=100)]
    )
    confirm_new_password = PasswordField(
        "Confirm New Password",
        validators=[
            DataRequired(),
            EqualTo("new_password", message="New passwords must match."),
        ],
    )
    submit = SubmitField("Change Password")


class SettingsForm(FlaskForm):
    theme_preference = SelectField(
        "Default Theme",
        choices=[("light", "Light Mode"), ("dark", "Dark Mode")],
        validators=[DataRequired()],
    )
    reminder_days = IntegerField(
        "Upcoming Payment Reminder Window (Days)",
        validators=[DataRequired(), NumberRange(min=1, max=30)],
        default=7,
    )
    currency_symbol = SelectField(
        "Currency Symbol",
        choices=[("₹", "₹ (INR)"), ("$", "$ (USD)"), ("€", "€ (EUR)"), ("£", "£ (GBP)")],
        default="₹",
    )
    submit = SubmitField("Save Settings")


class CategoryForm(FlaskForm):
    name = StringField("Category Name", validators=[DataRequired(), Length(max=60)])
    category_type = SelectField(
        "Category Type",
        choices=[("income", "Income"), ("expense", "Expense")],
        validators=[DataRequired()],
    )
    submit = SubmitField("Save Category")


class IncomeForm(FlaskForm):
    title = StringField("Title", validators=[DataRequired(), Length(max=120)])
    amount = DecimalField(
        "Amount (₹)",
        places=2,
        validators=[DataRequired(), _validate_positive_decimal],
    )
    category_id = SelectField("Category", coerce=int, validators=[DataRequired()])
    payment_method = SelectField(
        "Payment Method", choices=PAYMENT_METHODS, validators=[DataRequired()]
    )
    date = DateField("Date", default=date.today, validators=[DataRequired()])
    description = TextAreaField("Description", validators=[Optional(), Length(max=500)])
    submit = SubmitField("Save Income")


class ExpenseForm(FlaskForm):
    title = StringField("Title", validators=[DataRequired(), Length(max=120)])
    amount = DecimalField(
        "Amount (₹)",
        places=2,
        validators=[DataRequired(), _validate_positive_decimal],
    )
    category_id = SelectField("Category", coerce=int, validators=[DataRequired()])
    payment_method = SelectField(
        "Payment Method", choices=PAYMENT_METHODS, validators=[DataRequired()]
    )
    date = DateField("Date", default=date.today, validators=[DataRequired()])
    description = TextAreaField("Description", validators=[Optional(), Length(max=500)])
    submit = SubmitField("Save Expense")


class BudgetForm(FlaskForm):
    # category_id = 0 represents Overall Monthly Budget
    category_id = SelectField("Scope / Category", coerce=int, validators=[])
    month = SelectField("Month", coerce=int, choices=MONTH_CHOICES, validators=[DataRequired()])
    year = IntegerField(
        "Year", validators=[DataRequired(), NumberRange(min=2000, max=2100)]
    )
    amount = DecimalField(
        "Monthly Budget Limit (₹)",
        places=2,
        validators=[DataRequired(), _validate_positive_decimal],
    )
    submit = SubmitField("Save Budget")


class SavingsGoalForm(FlaskForm):
    name = StringField("Goal Name", validators=[DataRequired(), Length(max=100)])
    target_amount = DecimalField(
        "Target Amount (₹)",
        places=2,
        validators=[DataRequired(), _validate_positive_decimal],
    )
    target_date = DateField("Target Date", validators=[Optional()])
    description = TextAreaField("Description", validators=[Optional(), Length(max=500)])
    status = SelectField(
        "Status",
        choices=[("active", "Active"), ("completed", "Completed")],
        default="active",
    )
    submit = SubmitField("Save Goal")


class SavingsContributionForm(FlaskForm):
    amount = DecimalField(
        "Contribution Amount (₹)",
        places=2,
        validators=[DataRequired(), _validate_positive_decimal],
    )
    payment_method = SelectField(
        "Payment Method", choices=PAYMENT_METHODS, validators=[DataRequired()]
    )
    date = DateField("Date", default=date.today, validators=[DataRequired()])
    note = TextAreaField("Note", validators=[Optional(), Length(max=300)])
    submit = SubmitField("Add Contribution")


class ChittyForm(FlaskForm):
    name = StringField("Chitty Name", validators=[DataRequired(), Length(max=120)])
    company = StringField(
        "Chitty Company / Organizer", validators=[DataRequired(), Length(max=120)]
    )
    chitty_number = StringField(
        "Chitty Number", validators=[Optional(), Length(max=60)]
    )
    total_amount = DecimalField(
        "Total Chitty Amount (₹)",
        places=2,
        validators=[DataRequired(), _validate_positive_decimal],
    )
    monthly_installment = DecimalField(
        "Standard Monthly Installment (₹)",
        places=2,
        validators=[DataRequired(), _validate_positive_decimal],
    )
    total_installments = IntegerField(
        "Total Number of Installments",
        validators=[DataRequired(), NumberRange(min=1, max=360)],
    )
    start_date = DateField("Starting Date", default=date.today, validators=[DataRequired()])
    due_day = IntegerField(
        "Payment Due Day (1-31)",
        default=10,
        validators=[DataRequired(), NumberRange(min=1, max=31)],
    )
    status = SelectField(
        "Status",
        choices=[("active", "Active"), ("completed", "Completed")],
        default="active",
    )
    description = TextAreaField("Description", validators=[Optional(), Length(max=500)])
    submit = SubmitField("Save Chitty")


class ChittyInstallmentForm(FlaskForm):
    installment_number = IntegerField(
        "Installment Number", validators=[DataRequired(), NumberRange(min=1, max=360)]
    )
    standard_amount = DecimalField(
        "Standard Installment (₹)",
        places=2,
        validators=[DataRequired(), _validate_non_negative_decimal],
    )
    dividend = DecimalField(
        "Monthly Dividend (₹)",
        places=2,
        default=0,
        validators=[Optional(), _validate_non_negative_decimal],
    )
    auction_discount = DecimalField(
        "Auction Discount (₹)",
        places=2,
        default=0,
        validators=[Optional(), _validate_non_negative_decimal],
    )
    paid_amount = DecimalField(
        "Actual Paid Amount (₹)",
        places=2,
        validators=[DataRequired(), _validate_non_negative_decimal],
    )
    payment_date = DateField("Payment Date", default=date.today, validators=[DataRequired()])
    payment_method = SelectField(
        "Payment Method", choices=PAYMENT_METHODS, validators=[DataRequired()]
    )
    note = TextAreaField("Note", validators=[Optional(), Length(max=300)])
    submit = SubmitField("Record Payment")


class ChittyAuctionForm(FlaskForm):
    auction_date = DateField("Auction Date", default=date.today, validators=[DataRequired()])
    installment_number = IntegerField(
        "Installment # (Optional)", validators=[Optional(), NumberRange(min=1, max=360)]
    )
    auction_discount = DecimalField(
        "Auction Discount (₹)",
        places=2,
        default=0,
        validators=[Optional(), _validate_non_negative_decimal],
    )
    dividend = DecimalField(
        "Dividend (₹)",
        places=2,
        default=0,
        validators=[Optional(), _validate_non_negative_decimal],
    )
    prize_amount = DecimalField(
        "Prize Amount Received (₹)",
        places=2,
        default=0,
        validators=[Optional(), _validate_non_negative_decimal],
    )
    prize_received_date = DateField("Prize Receiving Date", validators=[Optional()])
    note = TextAreaField("Note", validators=[Optional(), Length(max=300)])
    submit = SubmitField("Save Auction / Prize")


class LoanForm(FlaskForm):
    name = StringField("Loan Name", validators=[DataRequired(), Length(max=120)])
    loan_type = SelectField(
        "Loan Type",
        choices=[
            ("borrowed", "Borrowed (Money Received)"),
            ("lent", "Lent (Money Given)"),
        ],
        validators=[DataRequired()],
    )
    counterparty_name = StringField(
        "Lender / Borrower Name", validators=[DataRequired(), Length(max=120)]
    )
    principal = DecimalField(
        "Principal Amount (₹)",
        places=2,
        validators=[DataRequired(), _validate_positive_decimal],
    )
    interest_rate = DecimalField(
        "Annual Interest Rate % (Optional)",
        places=2,
        validators=[Optional(), NumberRange(min=0, max=100)],
    )
    interest_type = SelectField(
        "Interest Type",
        choices=[("none", "No Interest"), ("simple", "Simple Interest")],
        default="none",
    )
    total_repayment = DecimalField(
        "Total Repayment Amount (₹)",
        places=2,
        validators=[DataRequired(), _validate_positive_decimal],
    )
    monthly_emi = DecimalField(
        "Monthly EMI (Optional, ₹)",
        places=2,
        validators=[Optional(), _validate_positive_decimal],
    )
    start_date = DateField("Starting Date", default=date.today, validators=[DataRequired()])
    due_date = DateField("Final Due Date (Optional)", validators=[Optional()])
    payment_due_day = IntegerField(
        "Monthly Due Day (1-31, Optional)",
        validators=[Optional(), NumberRange(min=1, max=31)],
    )
    status = SelectField(
        "Status",
        choices=[("active", "Active"), ("completed", "Completed")],
        default="active",
    )
    description = TextAreaField("Description", validators=[Optional(), Length(max=500)])
    submit = SubmitField("Save Loan")


class LoanPaymentForm(FlaskForm):
    payment_date = DateField("Payment Date", default=date.today, validators=[DataRequired()])
    principal_amount = DecimalField(
        "Principal Amount (₹)",
        places=2,
        default=0,
        validators=[DataRequired(), _validate_non_negative_decimal],
    )
    interest_amount = DecimalField(
        "Interest Amount (₹)",
        places=2,
        default=0,
        validators=[Optional(), _validate_non_negative_decimal],
    )
    payment_method = SelectField(
        "Payment Method", choices=PAYMENT_METHODS, validators=[DataRequired()]
    )
    note = TextAreaField("Note", validators=[Optional(), Length(max=300)])
    submit = SubmitField("Record Repayment")

    def validate(self, extra_validators=None):
        ok = super().validate(extra_validators=extra_validators)
        if not ok:
            return False
        prin = self.principal_amount.data or 0
        intr = self.interest_amount.data or 0
        if (prin + intr) <= 0:
            self.principal_amount.errors.append(
                "Total repayment (principal + interest) must be greater than zero."
            )
            return False
        return True
