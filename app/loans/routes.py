from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.extensions import db
from app.forms import LoanForm, LoanPaymentForm
from app.loans import bp
from app.models import Loan, LoanPayment
from app.utils import (
    paise_to_decimal,
    sync_loan_payment_interest_record,
    to_paise,
)


@bp.route("/", methods=["GET", "POST"])
@login_required
def index():
    form = LoanForm()
    if form.validate_on_submit():
        principal_paise = to_paise(form.principal.data)
        total_repay_paise = to_paise(form.total_repayment.data)
        if total_repay_paise < principal_paise:
            flash(
                "Total repayment amount cannot be less than the principal amount.",
                "danger",
            )
        else:
            loan = Loan(
                user_id=current_user.id,
                name=form.name.data.strip(),
                loan_type=form.loan_type.data,
                counterparty_name=form.counterparty_name.data.strip(),
                principal_paise=principal_paise,
                interest_rate=form.interest_rate.data,
                interest_type=form.interest_type.data,
                total_repayment_paise=total_repay_paise,
                monthly_emi_paise=to_paise(form.monthly_emi.data) if form.monthly_emi.data else None,
                start_date=form.start_date.data,
                due_date=form.due_date.data,
                payment_due_day=form.payment_due_day.data,
                status=form.status.data or "active",
                description=(form.description.data or "").strip() or None,
            )
            db.session.add(loan)
            db.session.commit()
            flash("Loan added successfully.", "success")
            return redirect(url_for("loans.index"))

    status_filter = request.args.get("status", "all").strip()
    type_filter = request.args.get("type", "all").strip()

    query = Loan.query.filter_by(user_id=current_user.id)
    if status_filter in ("active", "completed"):
        query = query.filter_by(status=status_filter)
    if type_filter in ("borrowed", "lent"):
        query = query.filter_by(loan_type=type_filter)

    loans = query.order_by(Loan.status.asc(), Loan.created_at.desc()).all()
    all_loans = Loan.query.filter_by(user_id=current_user.id).all()

    borrowed_loans = [l for l in all_loans if l.loan_type == "borrowed"]
    lent_loans = [l for l in all_loans if l.loan_type == "lent"]

    stats = {
        "total_borrowed": sum(l.principal_paise for l in borrowed_loans),
        "total_lent": sum(l.principal_paise for l in lent_loans),
        "total_repaid": sum(l.total_repaid_paise for l in borrowed_loans),
        "total_received": sum(l.total_repaid_paise for l in lent_loans),
        "pending_borrowed": sum(l.outstanding_paise for l in borrowed_loans if l.status == "active"),
        "pending_lent": sum(l.outstanding_paise for l in lent_loans if l.status == "active"),
    }

    return render_template(
        "loans/index.html",
        form=form,
        loans=loans,
        stats=stats,
        status_filter=status_filter,
        type_filter=type_filter,
        edit_loan=None,
    )


@bp.route("/<int:loan_id>", methods=["GET", "POST"])
@login_required
def detail(loan_id):
    loan = Loan.query.filter_by(id=loan_id, user_id=current_user.id).first_or_404()
    pay_form = LoanPaymentForm()

    if pay_form.validate_on_submit():
        principal_paise = to_paise(pay_form.principal_amount.data or 0)
        interest_paise = to_paise(pay_form.interest_amount.data or 0)
        lp = LoanPayment(
            user_id=current_user.id,
            loan_id=loan.id,
            payment_date=pay_form.payment_date.data,
            principal_paise=principal_paise,
            interest_paise=interest_paise,
            payment_method=pay_form.payment_method.data,
            note=(pay_form.note.data or "").strip() or None,
        )
        db.session.add(lp)
        db.session.flush()

        # Sync interest portion into Expense (borrowed) or Income (lent) once
        sync_loan_payment_interest_record(lp)

        if loan.outstanding_paise <= 0 and loan.status != "completed":
            loan.status = "completed"
            flash(f"Payment recorded! Loan '{loan.name}' is now marked fully paid.", "success")
        else:
            flash("Loan repayment recorded successfully.", "success")
        db.session.commit()
        return redirect(url_for("loans.detail", loan_id=loan.id))

    if request.method == "GET" and loan.monthly_emi_paise:
        pay_form.principal_amount.data = paise_to_decimal(
            min(loan.monthly_emi_paise, loan.principal_outstanding_paise or loan.monthly_emi_paise)
        )

    payments = loan.payments.all()
    return render_template(
        "loans/detail.html",
        loan=loan,
        pay_form=pay_form,
        payments=payments,
    )


@bp.route("/<int:loan_id>/edit", methods=["GET", "POST"])
@login_required
def edit(loan_id):
    loan = Loan.query.filter_by(id=loan_id, user_id=current_user.id).first_or_404()
    form = LoanForm(obj=loan)
    if request.method == "GET":
        form.principal.data = paise_to_decimal(loan.principal_paise)
        form.total_repayment.data = paise_to_decimal(loan.total_repayment_paise)
        form.monthly_emi.data = (
            paise_to_decimal(loan.monthly_emi_paise) if loan.monthly_emi_paise else None
        )

    if form.validate_on_submit():
        principal_paise = to_paise(form.principal.data)
        total_repay_paise = to_paise(form.total_repayment.data)
        if total_repay_paise < principal_paise:
            flash("Total repayment amount cannot be less than the principal amount.", "danger")
        else:
            old_type = loan.loan_type
            loan.name = form.name.data.strip()
            loan.loan_type = form.loan_type.data
            loan.counterparty_name = form.counterparty_name.data.strip()
            loan.principal_paise = principal_paise
            loan.interest_rate = form.interest_rate.data
            loan.interest_type = form.interest_type.data
            loan.total_repayment_paise = total_repay_paise
            loan.monthly_emi_paise = to_paise(form.monthly_emi.data) if form.monthly_emi.data else None
            loan.start_date = form.start_date.data
            loan.due_date = form.due_date.data
            loan.payment_due_day = form.payment_due_day.data
            loan.status = form.status.data
            loan.description = (form.description.data or "").strip() or None
            db.session.flush()
            if old_type != loan.loan_type:
                for p in loan.payments.all():
                    sync_loan_payment_interest_record(p)
            db.session.commit()
            flash("Loan updated successfully.", "success")
            return redirect(url_for("loans.detail", loan_id=loan.id))

    all_loans = Loan.query.filter_by(user_id=current_user.id).all()
    stats = {
        "total_borrowed": sum(l.principal_paise for l in all_loans if l.loan_type == "borrowed"),
        "total_lent": sum(l.principal_paise for l in all_loans if l.loan_type == "lent"),
        "total_repaid": sum(l.total_repaid_paise for l in all_loans if l.loan_type == "borrowed"),
        "total_received": sum(l.total_repaid_paise for l in all_loans if l.loan_type == "lent"),
        "pending_borrowed": sum(l.outstanding_paise for l in all_loans if l.loan_type == "borrowed" and l.status == "active"),
        "pending_lent": sum(l.outstanding_paise for l in all_loans if l.loan_type == "lent" and l.status == "active"),
    }
    return render_template(
        "loans/index.html",
        form=form,
        loans=all_loans,
        stats=stats,
        status_filter="all",
        type_filter="all",
        edit_loan=loan,
    )


@bp.route("/<int:loan_id>/complete", methods=["POST"])
@login_required
def toggle_complete(loan_id):
    loan = Loan.query.filter_by(id=loan_id, user_id=current_user.id).first_or_404()
    loan.status = "completed" if loan.status == "active" else "active"
    db.session.commit()
    flash(f"Loan marked as {loan.status}.", "success")
    return redirect(url_for("loans.detail", loan_id=loan.id))


@bp.route("/<int:loan_id>/delete", methods=["POST"])
@login_required
def delete(loan_id):
    loan = Loan.query.filter_by(id=loan_id, user_id=current_user.id).first_or_404()
    db.session.delete(loan)
    db.session.commit()
    flash("Loan and its payment history deleted.", "success")
    return redirect(url_for("loans.index"))


@bp.route("/payment/<int:payment_id>/delete", methods=["POST"])
@login_required
def delete_payment(payment_id):
    lp = LoanPayment.query.filter_by(id=payment_id, user_id=current_user.id).first_or_404()
    loan_id = lp.loan_id
    # Cascade deletes linked interest Income/Expense automatically
    db.session.delete(lp)
    db.session.commit()
    flash("Loan repayment deleted (linked interest entry updated).", "success")
    return redirect(url_for("loans.detail", loan_id=loan_id))
