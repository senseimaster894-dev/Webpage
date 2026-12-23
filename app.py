import os

import click
from dotenv import load_dotenv
from flask import Flask, redirect, render_template, session, url_for
from flask_login import LoginManager, current_user, login_user, logout_user
from flask_migrate import Migrate
from flask_wtf import CSRFProtect
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.pool import NullPool
from werkzeug.middleware.proxy_fix import ProxyFix

from forms import Login, Registration
from models import User, db

load_dotenv()
app = Flask(__name__)
production = bool(os.getenv("VERCEL")) or os.getenv("HAVEN_ENV") == "production"
uri = os.getenv("DATABASE_URL", "")
if uri.startswith(("postgresql://", "postgres://")):
    uri = "postgresql+psycopg://" + uri.split("://", 1)[1]
if not uri.startswith(("postgresql+psycopg://", "sqlite:///:memory:")) or not os.getenv("SECRET_KEY"):
    raise RuntimeError("Set DATABASE_URL and SECRET_KEY. See README.md.")
options = {"hide_parameters": True}
if uri.startswith("postgresql"):
    options.update(poolclass=NullPool, connect_args={"prepare_threshold": None, "connect_timeout": 10})
elif production or uri != "sqlite:///:memory:":
    raise RuntimeError("Production requires PostgreSQL.")

app.config.update(
    SECRET_KEY=os.environ["SECRET_KEY"],
    SQLALCHEMY_DATABASE_URI=uri,
    SQLALCHEMY_ENGINE_OPTIONS=options,
    DEBUG=not production and os.getenv("FLASK_DEBUG") == "1",
    SESSION_COOKIE_SECURE=production,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    PERMANENT_SESSION_LIFETIME=14 * 86400,
    SESSION_REFRESH_EACH_REQUEST=False,
)
if os.getenv("VERCEL"):
    app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1)

db.init_app(app)
Migrate(app, db)
CSRFProtect(app)
login = LoginManager(app)


@login.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


@app.after_request
def protect(response):
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.errorhandler(SQLAlchemyError)
def unavailable(error):
    db.session.rollback()
    app.logger.error("Haven database operation failed (%s)", type(error).__name__)
    return "Account service unavailable. Please try again later.", 503


@app.route("/", methods=["GET", "POST"], defaults={"register": False})
@app.route("/register/", methods=["GET", "POST"], defaults={"register": True})
def account(register):
    if current_user.is_authenticated:
        return render_template("page.html", member=current_user)
    form = Registration() if register else Login()
    invalid_login = False
    if form.validate_on_submit():
        email = form.username.data
        user = db.session.scalar(db.select(User).filter_by(email=email))
        if register:
            if user is None:
                user = User(first_name=form.first_name.data, email=email)
                user.set_password(form.password1.data)
                db.session.add(user)
                try:
                    db.session.commit()
                except IntegrityError:
                    db.session.rollback()
                    if not db.session.scalar(db.select(User.id).filter_by(email=email)):
                        raise
                else:
                    return signed_in(user)
            form.username.errors.append("This email is registered. Please sign in.")
        elif user and user.verify(form.password.data):
            db.session.commit()
            return signed_in(user)
        else:
            invalid_login = True
    return render_template("page.html", form=form, register=register, invalid_login=invalid_login)


def signed_in(user):
    session.clear()
    session.permanent = True
    login_user(user)
    return redirect(url_for("account", register=False))


@app.post("/logout/")
def signout():
    logout_user()
    session.clear()
    return redirect("/")


@app.cli.command("check-db")
def check_db():
    try:
        db.session.execute(db.select(User.id).limit(1))
    except SQLAlchemyError:
        raise click.ClickException("Check database connectivity and schema revision.") from None
    click.echo("Haven user table is readable.")


@app.cli.command("import-users")
@click.option("--apply", is_flag=True, help="Commit the import after checking every account.")
def import_users(apply):
    from legacy import copy_users
    try:
        copy_users(apply)
    except SQLAlchemyError:
        db.session.rollback()
        raise click.ClickException("Import failed. Check tables and permissions.") from None


if __name__ == "__main__":
    import webbrowser
    from threading import Timer

    Timer(2, webbrowser.open, args=("http://127.0.0.1:8000",)).start()
    app.run(host="127.0.0.1", port=8000, use_reloader=False)
