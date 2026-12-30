from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.chitty import bp
from app.extensions import db
from app.forms import ChittyAuctionForm, ChittyForm, ChittyInstallmentForm
from app.models import Chitty, ChittyAuction, ChittyInstallment
from app.utils import paise_to_decimal, to_paise


@bp.route("/", methods=["GET", "POST"])
@login_required
def index():
    form = ChittyForm()
    if form.validate_on_submit():
        chitty = Chitty(
            user_id=current_user.id,
            name=form.name.data.strip(),
            company=form.company.data.strip(),
            chitty_number=(form.chitty_number.data or "").strip() or None,
            total_amount_paise=to_paise(form.total_amount.data),
            monthly_installment_paise=to_paise(form.monthly_installment.data),
            total_installments=form.total_installments.data,
            start_date=form.start_date.data,
            due_day=form.due_day.data,
            status=form.status.data or "active",
            description=(form.description.data or "").strip() or None,
        )
        db.session.add(chitty)
        db.session.commit()
        flash("Chitty created successfully.", "success")
        return redirect(url_for("chitty.index"))

    status_filter = request.args.get("status", "all").strip()
    query = Chitty.query.filter_by(user_id=current_user.id)
    if status_filter in ("active", "completed"):
        query = query.filter_by(status=status_filter)

    chitties = query.order_by(Chitty.status.asc(), Chitty.created_at.desc()).all()
    all_chitties = Chitty.query.filter_by(user_id=current_user.id).all()
    total_paid = sum(c.total_paid_paise for c in all_chitties)
    total_dividend = sum(c.total_dividend_paise for c in all_chitties)
    total_prize = sum(c.total_prize_received_paise for c in all_chitties)

    return render_template(
        "chitty/index.html",
        form=form,
        chitties=chitties,
        status_filter=status_filter,
        active_count=sum(1 for c in all_chitties if c.status == "active"),
        completed_count=sum(1 for c in all_chitties if c.status == "completed"),
        total_paid=total_paid,
        total_dividend=total_dividend,
        total_prize=total_prize,
        edit_chitty=None,
    )


@bp.route("/<int:chitty_id>")
@login_required
def detail(chitty_id):
    chitty = Chitty.query.filter_by(id=chitty_id, user_id=current_user.id).first_or_404()
    inst_form = ChittyInstallmentForm()
    auction_form = ChittyAuctionForm()

    # Pre-fill next unpaid installment details for user convenience
    nxt = chitty.next_unpaid
    if nxt:
        inst_form.installment_number.data = nxt["installment_number"]
    inst_form.standard_amount.data = paise_to_decimal(chitty.monthly_installment_paise)
    inst_form.paid_amount.data = paise_to_decimal(chitty.monthly_installment_paise)

    paid_installments = chitty.installments.all()
    unpaid_schedule = chitty.unpaid_schedule
    auctions = chitty.auctions.all()

    return render_template(
        "chitty/detail.html",
        chitty=chitty,
        inst_form=inst_form,
        auction_form=auction_form,
        paid_installments=paid_installments,
        unpaid_schedule=unpaid_schedule,
        auctions=auctions,
    )


@bp.route("/<int:chitty_id>/edit", methods=["GET", "POST"])
@login_required
def edit(chitty_id):
    chitty = Chitty.query.filter_by(id=chitty_id, user_id=current_user.id).first_or_404()
    form = ChittyForm(obj=chitty)
    if request.method == "GET":
        form.total_amount.data = paise_to_decimal(chitty.total_amount_paise)
        form.monthly_installment.data = paise_to_decimal(chitty.monthly_installment_paise)

    if form.validate_on_submit():
        chitty.name = form.name.data.strip()
        chitty.company = form.company.data.strip()
        chitty.chitty_number = (form.chitty_number.data or "").strip() or None
        chitty.total_amount_paise = to_paise(form.total_amount.data)
        chitty.monthly_installment_paise = to_paise(form.monthly_installment.data)
        chitty.total_installments = form.total_installments.data
        chitty.start_date = form.start_date.data
        chitty.due_day = form.due_day.data
        chitty.status = form.status.data
        chitty.description = (form.description.data or "").strip() or None
        db.session.commit()
        flash("Chitty details updated successfully.", "success")
        return redirect(url_for("chitty.detail", chitty_id=chitty.id))

    all_chitties = Chitty.query.filter_by(user_id=current_user.id).all()
    return render_template(
        "chitty/index.html",
        form=form,
        chitties=all_chitties,
        status_filter="all",
        active_count=sum(1 for c in all_chitties if c.status == "active"),
        completed_count=sum(1 for c in all_chitties if c.status == "completed"),
        total_paid=sum(c.total_paid_paise for c in all_chitties),
        total_dividend=sum(c.total_dividend_paise for c in all_chitties),
        total_prize=sum(c.total_prize_received_paise for c in all_chitties),
        edit_chitty=chitty,
    )


@bp.route("/<int:chitty_id>/complete", methods=["POST"])
@login_required
def toggle_complete(chitty_id):
    chitty = Chitty.query.filter_by(id=chitty_id, user_id=current_user.id).first_or_404()
    chitty.status = "completed" if chitty.status == "active" else "active"
    db.session.commit()
    flash(f"Chitty marked as {chitty.status}.", "success")
    return redirect(url_for("chitty.detail", chitty_id=chitty.id))


@bp.route("/<int:chitty_id>/delete", methods=["POST"])
@login_required
def delete(chitty_id):
    chitty = Chitty.query.filter_by(id=chitty_id, user_id=current_user.id).first_or_404()
    db.session.delete(chitty)
    db.session.commit()
    flash("Chitty and its related records deleted.", "success")
    return redirect(url_for("chitty.index"))


@bp.route("/<int:chitty_id>/installments/add", methods=["POST"])
@login_required
def add_installment(chitty_id):
    chitty = Chitty.query.filter_by(id=chitty_id, user_id=current_user.id).first_or_404()
    form = ChittyInstallmentForm()
    if form.validate_on_submit():
        num = form.installment_number.data
        if num > chitty.total_installments:
            flash(
                f"Installment number cannot exceed total installments ({chitty.total_installments}).",
                "danger",
            )
            return redirect(url_for("chitty.detail", chitty_id=chitty.id))

        dup = ChittyInstallment.query.filter_by(
            chitty_id=chitty.id, installment_number=num
        ).first()
        if dup:
            flash(f"Installment #{num} is already recorded for this chitty.", "warning")
            return redirect(url_for("chitty.detail", chitty_id=chitty.id))

        inst = ChittyInstallment(
            user_id=current_user.id,
            chitty_id=chitty.id,
            installment_number=num,
            due_date=chitty.get_installment_due_date(num),
            standard_amount_paise=to_paise(form.standard_amount.data),
            dividend_paise=to_paise(form.dividend.data or 0),
            auction_discount_paise=to_paise(form.auction_discount.data or 0),
            paid_amount_paise=to_paise(form.paid_amount.data),
            payment_date=form.payment_date.data,
            payment_method=form.payment_method.data,
            note=(form.note.data or "").strip() or None,
        )
        db.session.add(inst)
        db.session.flush()

        if chitty.paid_installments_count >= chitty.total_installments:
            chitty.status = "completed"
            flash(
                f"Installment #{num} recorded! All installments paid — chitty marked completed.",
                "success",
            )
        else:
            flash(f"Installment #{num} payment recorded successfully.", "success")
        db.session.commit()
    else:
        for field_errors in form.errors.values():
            for err in field_errors:
                flash(err, "danger")
    return redirect(url_for("chitty.detail", chitty_id=chitty.id))


@bp.route("/installment/<int:installment_id>/delete", methods=["POST"])
@login_required
def delete_installment(installment_id):
    inst = ChittyInstallment.query.filter_by(
        id=installment_id, user_id=current_user.id
    ).first_or_404()
    chitty_id = inst.chitty_id
    db.session.delete(inst)
    db.session.commit()
    flash("Chitty installment payment removed.", "success")
    return redirect(url_for("chitty.detail", chitty_id=chitty_id))


@bp.route("/<int:chitty_id>/auctions/add", methods=["POST"])
@login_required
def add_auction(chitty_id):
    chitty = Chitty.query.filter_by(id=chitty_id, user_id=current_user.id).first_or_404()
    form = ChittyAuctionForm()
    if form.validate_on_submit():
        prize_paise = to_paise(form.prize_amount.data or 0)
        prize_date = form.prize_received_date.data
        if prize_paise > 0 and not prize_date:
            prize_date = form.auction_date.data

        auc = ChittyAuction(
            user_id=current_user.id,
            chitty_id=chitty.id,
            auction_date=form.auction_date.data,
            installment_number=form.installment_number.data,
            auction_discount_paise=to_paise(form.auction_discount.data or 0),
            dividend_paise=to_paise(form.dividend.data or 0),
            prize_amount_paise=prize_paise,
            prize_received_date=prize_date if prize_paise > 0 else form.prize_received_date.data,
            note=(form.note.data or "").strip() or None,
        )
        db.session.add(auc)
        db.session.commit()
        flash("Auction / prize record saved.", "success")
    else:
        for field_errors in form.errors.values():
            for err in field_errors:
                flash(err, "danger")
    return redirect(url_for("chitty.detail", chitty_id=chitty.id))


@bp.route("/auction/<int:auction_id>/delete", methods=["POST"])
@login_required
def delete_auction(auction_id):
    auc = ChittyAuction.query.filter_by(
        id=auction_id, user_id=current_user.id
    ).first_or_404()
    chitty_id = auc.chitty_id
    db.session.delete(auc)
    db.session.commit()
    flash("Auction record deleted.", "success")
    return redirect(url_for("chitty.detail", chitty_id=chitty_id))
