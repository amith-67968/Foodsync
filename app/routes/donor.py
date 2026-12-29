from datetime import datetime
from decimal import Decimal, InvalidOperation
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from sqlalchemy import select
from app import db
from app.authz import roles_required
from app.models import Donation, FoodRequest

donor_bp = Blueprint("donor", __name__)


def parse_dt(value):
    return datetime.fromisoformat(value)


@donor_bp.route("/")
@roles_required("donor")
def dashboard():
    donations = Donation.query.filter_by(donor_id=request_user_id()).order_by(Donation.created_at.desc()).limit(5).all()
    all_donations = Donation.query.filter_by(donor_id=request_user_id())
    return render_template("donor/dashboard.html", total=all_donations.count(), active=all_donations.filter(Donation.status == "available").count(), pending=FoodRequest.query.join(Donation).filter(Donation.donor_id == request_user_id(), FoodRequest.request_status == "pending").count(), approved=FoodRequest.query.join(Donation).filter(Donation.donor_id == request_user_id(), FoodRequest.request_status == "approved").count(), donations=donations)


def request_user_id():
    from flask_login import current_user
    return current_user.id


@donor_bp.route("/donations")
@roles_required("donor")
def donations():
    items = Donation.query.filter_by(donor_id=request_user_id()).order_by(Donation.created_at.desc()).all()
    return render_template("donor/donations.html", donations=items)


@donor_bp.route("/donations/new", methods=["GET", "POST"])
@roles_required("donor")
def new_donation():
    if request.method == "POST":
        try:
            qty = Decimal(request.form.get("quantity", "0"))
            prepared = parse_dt(request.form["preparation_datetime"])
            deadline = parse_dt(request.form["pickup_deadline"])
            if qty <= 0 or deadline <= datetime.now() or deadline < prepared:
                raise ValueError("Quantity must be positive and pickup deadline must be in the future and after preparation.")
            donation = Donation(donor_id=request_user_id(), food_name=request.form["food_name"].strip(), food_category=request.form["food_category"], description=request.form.get("description", "").strip(), quantity=qty, available_quantity=qty, unit=request.form["unit"].strip(), preparation_datetime=prepared, storage_instructions=request.form["storage_instructions"].strip(), pickup_deadline=deadline, pickup_location=request.form["pickup_location"].strip())
            if not all([donation.food_name, donation.unit, donation.storage_instructions, donation.pickup_location]):
                raise ValueError("Please complete all required fields.")
            db.session.add(donation)
            db.session.commit()
            flash("Donation listed for nearby organizations.", "success")
            return redirect(url_for("donor.donations"))
        except (ValueError, KeyError, InvalidOperation) as exc:
            db.session.rollback()
            flash(str(exc) or "Enter a valid quantity and date.", "error")
    return render_template("donor/donation_form.html")


@donor_bp.route("/donations/<int:donation_id>/edit", methods=["GET", "POST"])
@roles_required("donor")
def edit_donation(donation_id):
    donation = db.session.get(Donation, donation_id)
    if not donation or donation.donor_id != request_user_id(): abort(404)
    if donation.status != "available" or FoodRequest.query.filter_by(donation_id=donation.id, request_status="approved").first():
        flash("Only available donations without approved requests can be edited.", "error")
        return redirect(url_for("donor.donations"))
    if request.method == "POST":
        try:
            qty = Decimal(request.form["quantity"])
            prepared, deadline = parse_dt(request.form["preparation_datetime"]), parse_dt(request.form["pickup_deadline"])
            reserved = donation.quantity - donation.available_quantity
            if qty <= 0 or qty < reserved or deadline <= datetime.now() or deadline < prepared: raise ValueError("Quantity or dates are invalid.")
            donation.food_name = request.form["food_name"].strip(); donation.food_category = request.form["food_category"]
            donation.description = request.form.get("description", "").strip(); donation.quantity = qty
            donation.available_quantity = qty - reserved; donation.unit = request.form["unit"].strip()
            donation.preparation_datetime = prepared; donation.storage_instructions = request.form["storage_instructions"].strip()
            donation.pickup_deadline = deadline; donation.pickup_location = request.form["pickup_location"].strip()
            db.session.commit(); flash("Donation updated.", "success"); return redirect(url_for("donor.donations"))
        except (ValueError, KeyError, InvalidOperation) as exc:
            db.session.rollback(); flash(str(exc) or "Enter valid values.", "error")
    return render_template("donor/donation_form.html", donation=donation)


@donor_bp.route("/donations/<int:donation_id>/delete", methods=["POST"])
@roles_required("donor")
def delete_donation(donation_id):
    donation = db.session.get(Donation, donation_id)
    if not donation or donation.donor_id != request_user_id(): abort(404)
    if FoodRequest.query.filter_by(donation_id=donation.id, request_status="approved").first():
        flash("This donation has an approved request and cannot be removed.", "error")
    else:
        db.session.delete(donation); db.session.commit(); flash("Donation removed.", "success")
    return redirect(url_for("donor.donations"))


@donor_bp.route("/requests")
@roles_required("donor")
def incoming_requests():
    items = FoodRequest.query.join(Donation).filter(Donation.donor_id == request_user_id()).order_by(FoodRequest.created_at.desc()).all()
    return render_template("donor/requests.html", requests=items)


@donor_bp.route("/requests/<int:request_id>/<action>", methods=["POST"])
@roles_required("donor")
def decide_request(request_id, action):
    if action not in ("approve", "reject"): abort(404)
    try:
        # Lock both rows in PostgreSQL so concurrent approvals cannot oversell.
        item = db.session.execute(select(FoodRequest).where(FoodRequest.id == request_id).with_for_update()).scalar_one_or_none()
        if not item or item.donation.donor_id != request_user_id(): abort(404)
        donation = db.session.execute(select(Donation).where(Donation.id == item.donation_id).with_for_update()).scalar_one()
        if item.request_status != "pending": raise ValueError("This request has already been handled.")
        if action == "approve":
            if item.requested_quantity <= 0 or item.requested_quantity > donation.available_quantity: raise ValueError("Not enough food remains to approve this request.")
            donation.available_quantity -= item.requested_quantity
            donation.status = "fulfilled" if donation.available_quantity == 0 else "available"
            item.request_status = "approved"
        else:
            item.request_status = "rejected"
        db.session.commit(); flash(f"Request {item.request_status}.", "success")
    except ValueError as exc:
        db.session.rollback(); flash(str(exc), "error")
    return redirect(url_for("donor.incoming_requests"))
