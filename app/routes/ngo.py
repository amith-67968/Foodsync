from datetime import datetime
from decimal import Decimal, InvalidOperation
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user
from app import db
from app.authz import roles_required
from app.models import Donation, FoodRequest

ngo_bp = Blueprint("ngo", __name__)


@ngo_bp.route("/")
@roles_required("ngo")
def dashboard():
    requests_q = FoodRequest.query.filter_by(ngo_id=current_user.id)
    return render_template("ngo/dashboard.html", available=Donation.query.filter(Donation.status == "available", Donation.available_quantity > 0, Donation.pickup_deadline > datetime.now()).count(), total=requests_q.count(), pending=requests_q.filter_by(request_status="pending").count(), approved=requests_q.filter_by(request_status="approved").count(), collected=requests_q.filter_by(request_status="collected").count(), recent=requests_q.order_by(FoodRequest.created_at.desc()).limit(5).all())


@ngo_bp.route("/donations")
@roles_required("ngo")
def browse():
    query = Donation.query.filter(Donation.status == "available", Donation.available_quantity > 0, Donation.pickup_deadline > datetime.now())
    term, location = request.args.get("q", "").strip(), request.args.get("location", "").strip()
    if term: query = query.filter(Donation.food_name.ilike(f"%{term}%"))
    if location: query = query.filter(Donation.pickup_location.ilike(f"%{location}%"))
    return render_template("ngo/browse.html", donations=query.order_by(Donation.pickup_deadline).all(), q=term, location=location)


@ngo_bp.route("/donations/<int:donation_id>", methods=["GET", "POST"])
@roles_required("ngo")
def detail(donation_id):
    donation = db.session.get(Donation, donation_id)
    if not donation: abort(404)
    if request.method == "POST":
        try:
            qty = Decimal(request.form.get("quantity", "0"))
            if donation.status != "available" or donation.pickup_deadline <= datetime.now(): raise ValueError("This donation is no longer available.")
            if qty <= 0 or qty > donation.available_quantity: raise ValueError("Requested quantity must be positive and no greater than the available amount.")
            existing = FoodRequest.query.filter_by(donation_id=donation.id, ngo_id=current_user.id, request_status="pending").first()
            if existing: raise ValueError("You already have a pending request for this donation.")
            item = FoodRequest(donation_id=donation.id, ngo_id=current_user.id, requested_quantity=qty, message=request.form.get("message", "").strip())
            db.session.add(item); db.session.commit(); flash("Your request was sent to the donor.", "success"); return redirect(url_for("ngo.my_requests"))
        except (ValueError, InvalidOperation) as exc:
            db.session.rollback(); flash(str(exc) or "Enter a valid quantity.", "error")
    return render_template("ngo/detail.html", donation=donation)


@ngo_bp.route("/requests")
@roles_required("ngo")
def my_requests():
    items = FoodRequest.query.filter_by(ngo_id=current_user.id).order_by(FoodRequest.created_at.desc()).all()
    return render_template("ngo/requests.html", requests=items)


@ngo_bp.route("/requests/<int:request_id>/collected", methods=["POST"])
@roles_required("ngo")
def mark_collected(request_id):
    item = db.session.get(FoodRequest, request_id)
    if not item or item.ngo_id != current_user.id: abort(404)
    if item.request_status != "approved":
        flash("Only approved requests can be marked collected.", "error")
    else:
        item.request_status = "collected"; db.session.commit(); flash("Collection recorded. Thank you for coordinating the pickup.", "success")
    return redirect(url_for("ngo.my_requests"))
