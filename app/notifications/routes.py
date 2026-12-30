from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.extensions import db
from app.models import Notification
from app.notifications import bp


@bp.route("/")
@login_required
def index():
    filter_status = request.args.get("status", "all").strip()
    query = Notification.query.filter_by(user_id=current_user.id)
    if filter_status == "unread":
        query = query.filter_by(is_read=False)
    elif filter_status == "read":
        query = query.filter_by(is_read=True)

    items = query.order_by(Notification.is_read.asc(), Notification.created_at.desc()).all()
    unread_count = Notification.query.filter_by(
        user_id=current_user.id, is_read=False
    ).count()
    return render_template(
        "notifications/index.html",
        items=items,
        filter_status=filter_status,
        unread_count=unread_count,
    )


@bp.route("/<int:notif_id>/read", methods=["POST"])
@login_required
def mark_read(notif_id):
    notif = Notification.query.filter_by(
        id=notif_id, user_id=current_user.id
    ).first_or_404()
    notif.is_read = True
    db.session.commit()
    next_url = request.form.get("next")
    if next_url and next_url.startswith("/") and not next_url.startswith("//"):
        return redirect(next_url)
    return redirect(url_for("notifications.index"))


@bp.route("/mark-all-read", methods=["POST"])
@login_required
def mark_all_read():
    Notification.query.filter_by(user_id=current_user.id, is_read=False).update(
        {"is_read": True}
    )
    db.session.commit()
    flash("All notifications marked as read.", "success")
    return redirect(url_for("notifications.index"))


@bp.route("/<int:notif_id>/delete", methods=["POST"])
@login_required
def delete(notif_id):
    notif = Notification.query.filter_by(
        id=notif_id, user_id=current_user.id
    ).first_or_404()
    db.session.delete(notif)
    db.session.commit()
    flash("Notification removed.", "success")
    return redirect(url_for("notifications.index"))
