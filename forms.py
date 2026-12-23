import gzip
from pathlib import Path

from flask_wtf import FlaskForm
from wtforms import EmailField, PasswordField, StringField
from wtforms.validators import DataRequired, Email, EqualTo, InputRequired, Length, ValidationError

from models import normalize

with gzip.open(Path(__file__).with_name("common-passwords.txt.gz"), "rt", encoding="utf8") as source:
    COMMON = frozenset(source.read().splitlines())


def email_field():
    return EmailField("Email", [DataRequired(), Length(max=150), Email()],
                      filters=[normalize], render_kw={"placeholder": "you@example.com",
                                                      "autocomplete": "email"})


class Login(FlaskForm):
    username = email_field()
    password = PasswordField("Password", [InputRequired()],
                             render_kw={"placeholder": "Your password", "autocomplete": "current-password"})


class Registration(FlaskForm):
    first_name = StringField("First name", [DataRequired(), Length(max=150)],
                             filters=[lambda value: (value or "").strip()],
                             render_kw={"placeholder": "Your first name"})
    username = email_field()
    password1 = PasswordField("Password", [InputRequired(), Length(min=8)],
                              render_kw={"placeholder": "At least 8 characters", "autocomplete": "new-password"})
    password2 = PasswordField("Password confirmation",
                              [InputRequired(), EqualTo("password1", message="Passwords do not match.")],
                              render_kw={"placeholder": "Repeat your password", "autocomplete": "new-password"})

    def validate_password1(self, field):
        if field.data.isdigit():
            raise ValidationError("This password is entirely numeric.")
        if normalize(field.data) in COMMON:
            raise ValidationError("This password is too common.")
