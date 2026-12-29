"""End-to-end smoke coverage using SQLite, without requiring Supabase access."""
import unittest
from datetime import datetime, timedelta
from app import create_app, db
from app.models import User, Donation, FoodRequest


class TestFoodSyncWorkflow(unittest.TestCase):
    def setUp(self):
        class TestConfig:
            TESTING = True
            SECRET_KEY = "test-secret"
            SQLALCHEMY_DATABASE_URI = "sqlite://"
            SQLALCHEMY_TRACK_MODIFICATIONS = False

        self.app = create_app(TestConfig)
        self.context = self.app.app_context()
        self.context.push()
        db.create_all()
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def register(self, role, email, name):
        return self.client.post(f"/register/{role}", data={
            "full_name": name, "email": email, "phone": "555-0100",
            "address": "Community address", "password": "foodsync-test-123",
        }, follow_redirects=True)

    def login(self, email):
        return self.client.post("/login", data={"email": email, "password": "foodsync-test-123"}, follow_redirects=True)

    def test_donation_request_approval_and_collection(self):
        self.assertIn(b"Account created", self.register("donor", "donor@example.org", "Local Donor").data)
        self.login("donor@example.org")
        prep = datetime.now() - timedelta(minutes=10)
        deadline = datetime.now() + timedelta(days=1)
        response = self.client.post("/donor/donations/new", data={
            "food_name": "Vegetable meals", "food_category": "Prepared meals",
            "description": "Sealed trays", "quantity": "20", "unit": "servings",
            "preparation_datetime": prep.strftime("%Y-%m-%dT%H:%M"),
            "storage_instructions": "Keep chilled", "pickup_deadline": deadline.strftime("%Y-%m-%dT%H:%M"),
            "pickup_location": "North center",
        }, follow_redirects=True)
        self.assertIn(b"Donation listed", response.data)
        donation = Donation.query.one()
        self.client.get("/logout")

        self.assertIn(b"Account created", self.register("ngo", "ngo@example.org", "Community NGO").data)
        self.login("ngo@example.org")
        response = self.client.post(f"/ngo/donations/{donation.id}", data={"quantity": "8", "message": "We can collect this afternoon."}, follow_redirects=True)
        self.assertIn(b"request was sent", response.data)
        self.client.get("/logout")

        self.login("donor@example.org")
        request_item = FoodRequest.query.one()
        response = self.client.post(f"/donor/requests/{request_item.id}/approve", follow_redirects=True)
        self.assertIn(b"Request approved", response.data)
        db.session.refresh(donation)
        self.assertEqual(float(donation.available_quantity), 12.0)
        self.client.get("/logout")

        self.login("ngo@example.org")
        response = self.client.post(f"/ngo/requests/{request_item.id}/collected", follow_redirects=True)
        self.assertIn(b"Collection recorded", response.data)
        db.session.refresh(request_item)
        self.assertEqual(request_item.request_status, "collected")

    def test_role_guard_blocks_wrong_dashboard(self):
        self.register("donor", "guard@example.org", "Guard Donor")
        self.login("guard@example.org")
        response = self.client.get("/admin/")
        self.assertEqual(response.status_code, 403)

    def test_health_check_and_database_init_command(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"status": "ok", "database": "connected"})
        result = self.app.test_cli_runner().invoke(args=["init-db"])
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("tables are ready", result.output)

    def test_backend_rejects_request_above_available_quantity(self):
        donor = User(full_name="Donor", email="d@example.org", password_hash="unused", phone="x", address="x", role="donor")
        donor.set_password("foodsync-test-123")
        ngo = User(full_name="NGO", email="n@example.org", password_hash="unused", phone="x", address="x", role="ngo")
        ngo.set_password("foodsync-test-123")
        db.session.add_all([donor, ngo]); db.session.flush()
        now = datetime.now()
        donation = Donation(donor_id=donor.id, food_name="Apples", food_category="Produce", quantity=5, available_quantity=5, unit="kg", preparation_datetime=now, storage_instructions="Cool and dry", pickup_deadline=now + timedelta(days=1), pickup_location="Center")
        db.session.add(donation); db.session.commit()
        self.login("n@example.org")
        response = self.client.post(f"/ngo/donations/{donation.id}", data={"quantity": "6"}, follow_redirects=True)
        self.assertIn(b"no greater than the available amount", response.data)
        self.assertEqual(FoodRequest.query.count(), 0)

    def test_admin_monitoring_and_account_deactivation(self):
        self.register("ngo", "managed@example.org", "Managed NGO")
        admin = User(full_name="Platform Admin", email="admin@example.org", password_hash="unused", phone="", address="", role="admin")
        admin.set_password("foodsync-test-123")
        db.session.add(admin)
        db.session.commit()
        self.login("admin@example.org")
        self.assertEqual(self.client.get("/admin/").status_code, 200)
        self.assertEqual(self.client.get("/admin/donations").status_code, 200)
        self.assertEqual(self.client.get("/admin/requests").status_code, 200)
        managed_user = User.query.filter_by(email="managed@example.org").one()
        response = self.client.post(f"/admin/users/{managed_user.id}/toggle", follow_redirects=True)
        self.assertIn(b"account is inactive", response.data)
        db.session.refresh(managed_user)
        self.assertEqual(managed_user.account_status, "inactive")


if __name__ == "__main__":
    unittest.main()
