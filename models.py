import base64
import hashlib
import hmac

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()


def normalize(value):
    return value.strip().lower() if value else value


class User(UserMixin, db.Model):
    __tablename__ = "haven_users"
    __table_args__ = (
        db.CheckConstraint("email = lower(trim(email))", name="normalized_email"),
    )

    id = db.Column(db.Integer, primary_key=True)
    first_name = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password_hash = db.Column(db.Text, nullable=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def verify(self, password):
        if not self.password_hash.startswith("pbkdf2_sha256$"):
            return check_password_hash(self.password_hash, password)

        # Only imported accounts use the original PBKDF2 encoding.
        _, rounds, salt, expected = self.password_hash.split("$")
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), int(rounds))
        if not hmac.compare_digest(base64.b64encode(digest), expected.encode()):
            return False
        self.set_password(password)
        return True
