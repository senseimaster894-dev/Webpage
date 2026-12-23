import os
import re
import unittest
from unittest.mock import patch

from flask_migrate import upgrade
from werkzeug.security import check_password_hash

with patch.dict(os.environ, DATABASE_URL="sqlite:///:memory:", SECRET_KEY="test-only",
                HAVEN_ENV="test", VERCEL="", FLASK_DEBUG="0"):
    from app import app, db, User

assert app.config["SQLALCHEMY_DATABASE_URI"] == "sqlite:///:memory:"
app.config["TESTING"] = True
PASSWORD = "Haven-Example-873!"
EMAIL = "Alex@Example.com"


class Accounts(unittest.TestCase):
    def setUp(self):
        with app.app_context():
            self.assertEqual((db.engine.name, db.engine.url.database), ("sqlite", ":memory:"))
            db.engine.dispose()
            upgrade()
        self.client = app.test_client()

    def submit(self, path, **data):
        page = self.client.get("/" if path == "/logout/" else path).text
        self.assertIn(f'action="{path}"', page)
        for key in data:
            self.assertIn(f'name="{key}"', page)
        token = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', page)[1]
        return self.client.post(path, data=dict(data, csrf_token=token), follow_redirects=True).text

    def register(self, **changes):
        fields = dict(first_name="Alex", username=EMAIL, password1=PASSWORD, password2=PASSWORD)
        return self.submit("/register/", **(fields | changes))

    def test_registration_session_logout_and_login(self):
        self.assertIn("Welcome Alex", self.register())
        self.assertIn("Welcome Alex", self.client.get("/register/").text)
        self.assertIn("Welcome back", app.test_client().get("/").text)
        self.assertIn("Welcome back", self.submit("/logout/"))
        self.assertIn("Check your email", self.submit("/", username=EMAIL, password="wrong"))
        self.assertIn("Welcome Alex", self.submit("/", username=" ALEX@example.com ", password=PASSWORD))

    def test_duplicate_and_hash(self):
        self.register()
        self.submit("/logout/")
        self.assertIn("registered", self.register(username=EMAIL.lower()))
        with app.app_context():
            user = db.session.scalars(db.select(User)).one()
            self.assertEqual(user.email, EMAIL.lower())
            self.assertNotIn(PASSWORD, user.password_hash)
            self.assertTrue(check_password_hash(user.password_hash, PASSWORD))

    def test_validation(self):
        for fields, message in [
            (dict(first_name="   "), "required"),
            (dict(username="bad"), "Invalid email"),
            (dict(password2="different"), "do not match"),
            (dict(password1="short", password2="short"), "8 characters"),
            (dict(password1="password", password2="password"), "too common"),
            (dict(password1="987654321", password2="987654321"), "entirely numeric"),
        ]:
            with self.subTest(fields=fields):
                self.assertIn(message, self.register(**fields))
        with app.app_context():
            self.assertIsNone(db.session.scalar(db.select(User)))

    def test_csrf(self):
        for path in ["/", "/register/", "/logout/"]:
            for data in [{}, {"csrf_token": "invalid"}]:
                self.assertEqual(self.client.post(path, data=data).status_code, 400)
        self.assertEqual(self.client.get("/logout/").status_code, 405)
        self.register()
        self.assertEqual(self.client.post("/logout/").status_code, 400)
        self.assertIn("Welcome Alex", self.client.get("/").text)

    def test_import(self):
        import hashlib
        import base64

        encoded = base64.b64encode(hashlib.pbkdf2_hmac("sha256", PASSWORD.encode(), b"salt", 10000)).decode()
        original = "pbkdf2_sha256$10000$salt$" + encoded
        with app.app_context():
            db.session.execute(db.text("CREATE TABLE auth_user (id int, username text, email text, "
                                       "first_name text, password text, is_active boolean)"))
            db.session.execute(db.text("INSERT INTO auth_user VALUES (1,:email,:email,'Alex',:hash,true)"),
                               dict(email=EMAIL, hash=original))
            db.session.commit()
        runner = app.test_cli_runner()
        self.assertIn("Dry run", runner.invoke(args=["import-users"]).output)
        self.assertIn("1 active", runner.invoke(args=["import-users", "--apply"]).output)
        self.assertIn("Check your email", self.submit("/", username=EMAIL, password="wrong"))
        self.assertIn("Welcome Alex", self.submit("/", username=EMAIL, password=PASSWORD))
        with app.app_context():
            self.assertEqual(db.session.scalar(db.text("SELECT password FROM auth_user")), original)
            self.assertTrue(check_password_hash(db.session.scalar(db.select(User.password_hash)), PASSWORD))
