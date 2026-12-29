from datetime import datetime
from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash
from sqlalchemy import CheckConstraint
from app import db, login_manager


class User(UserMixin, db.Model):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("role IN ('donor', 'ngo', 'admin')", name="ck_users_role"), CheckConstraint("account_status IN ('active', 'inactive')", name="ck_users_status"))
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    phone = db.Column(db.String(40), nullable=False)
    address = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(10), nullable=False)  # donor, ngo, admin
    account_status = db.Column(db.String(10), nullable=False, default="active")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    donations = db.relationship("Donation", back_populates="donor", cascade="all, delete-orphan")
    requests = db.relationship("FoodRequest", back_populates="ngo", foreign_keys="FoodRequest.ngo_id")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def get_id(self):
        return str(self.id)


class Donation(db.Model):
    __tablename__ = "donations"
    __table_args__ = (CheckConstraint("quantity > 0", name="ck_donations_quantity_positive"), CheckConstraint("available_quantity >= 0 AND available_quantity <= quantity", name="ck_donations_available_range"), CheckConstraint("status IN ('available', 'fulfilled', 'cancelled')", name="ck_donations_status"))
    id = db.Column(db.Integer, primary_key=True)
    donor_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    food_name = db.Column(db.String(120), nullable=False)
    food_category = db.Column(db.String(60), nullable=False)
    description = db.Column(db.Text, nullable=True)
    quantity = db.Column(db.Numeric(10, 2), nullable=False)
    available_quantity = db.Column(db.Numeric(10, 2), nullable=False)
    unit = db.Column(db.String(30), nullable=False)
    preparation_datetime = db.Column(db.DateTime, nullable=False)
    storage_instructions = db.Column(db.String(255), nullable=False)
    pickup_deadline = db.Column(db.DateTime, nullable=False)
    pickup_location = db.Column(db.String(255), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="available", index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    donor = db.relationship("User", back_populates="donations")
    requests = db.relationship("FoodRequest", back_populates="donation", cascade="all, delete-orphan")


class FoodRequest(db.Model):
    __tablename__ = "food_requests"
    __table_args__ = (CheckConstraint("requested_quantity > 0", name="ck_food_requests_quantity_positive"), CheckConstraint("request_status IN ('pending', 'approved', 'rejected', 'collected')", name="ck_food_requests_status"))
    id = db.Column(db.Integer, primary_key=True)
    donation_id = db.Column(db.Integer, db.ForeignKey("donations.id", ondelete="CASCADE"), nullable=False, index=True)
    ngo_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    requested_quantity = db.Column(db.Numeric(10, 2), nullable=False)
    message = db.Column(db.Text, nullable=True)
    request_status = db.Column(db.String(20), nullable=False, default="pending", index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    donation = db.relationship("Donation", back_populates="requests")
    ngo = db.relationship("User", back_populates="requests", foreign_keys=[ngo_id])


@login_manager.user_loader
def load_user(user_id):
    try:
        user = db.session.get(User, int(user_id))
        return user if user and user.account_status == "active" else None
    except (TypeError, ValueError):
        return None
