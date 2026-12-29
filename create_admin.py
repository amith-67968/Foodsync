"""Create or update an administrator from an interactive secure prompt."""
import getpass
from app import create_app, db
from app.models import User

app = create_app()

with app.app_context():
    email = input("Admin email: ").strip().lower()
    name = input("Admin full name: ").strip()
    password = getpass.getpass("Admin password (8+ characters): ")
    if not email or not name or len(password) < 8:
        raise SystemExit("Email, name and a password of at least 8 characters are required.")
    user = User.query.filter_by(email=email).first()
    if user and user.role != "admin":
        raise SystemExit("That email is already used by a public account.")
    if not user:
        user = User(full_name=name, email=email, phone="", address="", role="admin")
        db.session.add(user)
    user.full_name = name
    user.set_password(password)
    user.account_status = "active"
    db.session.commit()
    print("Administrator is ready.")
