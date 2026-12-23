"""One-time, insert-only import from Haven's original auth_user."""
import re

import click
from email_validator import EmailNotValidError, validate_email

from models import User, db, normalize


def copy_users(apply):
    existing = set(db.session.scalars(db.select(User.email)))
    pending = []
    rows = db.session.execute(db.text(
        "SELECT id, username, email, first_name, password FROM auth_user WHERE is_active"
    ))
    for row in rows:
        email = normalize(row.username)
        try:
            validate_email(email, check_deliverability=False)
        except EmailNotValidError:
            raise click.ClickException(f"Invalid username at source ID {row.id}.") from None
        if len(email) > 150 or email in existing or (row.email and normalize(row.email) != email):
            raise click.ClickException(f"Conflicting email at source ID {row.id}.")
        if not re.fullmatch(r"pbkdf2_sha256\$[1-9][0-9]{0,6}\$[a-zA-Z0-9]+\$[a-zA-Z0-9+/]{43}=", row.password):
            raise click.ClickException(f"Unsupported password format at source ID {row.id}.")
        existing.add(email)
        pending.append(User(first_name=row.first_name, email=email, password_hash=row.password))
    if apply:
        db.session.add_all(pending)
        db.session.commit()
    click.echo(f"{len(pending)} active accounts " + ("imported." if apply else "eligible. Dry run only."))
