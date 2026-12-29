from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_user, logout_user
from sqlalchemy import func
from app import db
from app.models import User

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for(f"{current_user.role}.dashboard"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter(func.lower(User.email) == email).first()
        if user and user.check_password(password) and user.account_status == "active":
            login_user(user)
            return redirect(request.args.get("next") or url_for(f"{user.role}.dashboard"))
        flash("Email or password is incorrect, or the account is inactive.", "error")
    return render_template("login.html")


@auth_bp.route("/register/<role>", methods=["GET", "POST"])
def register(role):
    if role not in ("donor", "ngo"):
        return redirect(url_for("auth.register", role="donor"))
    if request.method == "POST":
        name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        address = request.form.get("address", "").strip()
        password = request.form.get("password", "")
        if not all([name, email, phone, address]) or len(password) < 8:
            flash("Complete every field and use a password of at least 8 characters.", "error")
        elif User.query.filter(func.lower(User.email) == email).first():
            flash("An account with that email already exists.", "error")
        else:
            user = User(full_name=name, email=email, phone=phone, address=address, role=role)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            flash("Account created. You can now sign in.", "success")
            return redirect(url_for("auth.login"))
    return render_template("register.html", role=role)


@auth_bp.route("/logout")
def logout():
    logout_user()
    flash("You have been signed out.", "success")
    return redirect(url_for("index"))
