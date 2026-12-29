from flask import Blueprint, abort, flash, redirect, render_template, url_for
from sqlalchemy import func
from app import db
from app.authz import roles_required
from app.models import Donation, FoodRequest, User

admin_bp = Blueprint("admin", __name__)


@admin_bp.route("/")
@roles_required("admin")
def dashboard():
    activity = FoodRequest.query.order_by(FoodRequest.created_at.desc()).limit(8).all()
    return render_template("admin/dashboard.html", users=User.query.count(), donors=User.query.filter_by(role="donor").count(), ngos=User.query.filter_by(role="ngo").count(), donations=Donation.query.count(), requests=FoodRequest.query.count(), collected=FoodRequest.query.filter_by(request_status="collected").count(), activity=activity)


@admin_bp.route("/users")
@roles_required("admin")
def users():
    return render_template("admin/users.html", users=User.query.filter(User.role != "admin").order_by(User.created_at.desc()).all())


@admin_bp.route("/users/<int:user_id>/toggle", methods=["POST"])
@roles_required("admin")
def toggle_user(user_id):
    user = db.session.get(User, user_id)
    if not user or user.role == "admin": abort(404)
    user.account_status = "inactive" if user.account_status == "active" else "active"
    db.session.commit(); flash(f"{user.full_name}'s account is {user.account_status}.", "success")
    return redirect(url_for("admin.users"))


@admin_bp.route("/donations")
@roles_required("admin")
def donations():
    return render_template("admin/donations.html", donations=Donation.query.order_by(Donation.created_at.desc()).all())


@admin_bp.route("/requests")
@roles_required("admin")
def requests():
    return render_template("admin/requests.html", requests=FoodRequest.query.order_by(FoodRequest.created_at.desc()).all())
