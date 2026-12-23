from pathlib import Path
import os
import secrets
import sys
from getpass import getpass

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / ".deps"))
import django
from django.conf import settings


HOST = os.environ.get("RENDER_EXTERNAL_HOSTNAME")
if os.environ.get("RENDER") and not HOST:
    raise RuntimeError("Missing Render hostname")

def database():
    if sys.argv[1:] == ["--test"]:
        return dict(ENGINE="django.db.backends.sqlite3", NAME=":memory:")
    if HOST:
        import dj_database_url
        return dj_database_url.parse(os.environ["DATABASE_URL"])
    import psycopg
    from psycopg import sql
    options = dict(host=os.getenv("PGHOST", "localhost"), port=os.getenv("PGPORT", "5432"),
                   user=os.getenv("PGUSER", "postgres"), password=os.getenv("PGPASSWORD"))
    if not options["password"]:
        options["password"] = getpass(f"PostgreSQL password for {options['user']}: ")
    name = os.getenv("PGDATABASE") or "haven_accounts"
    try:
        with psycopg.connect(dbname=name, **options):
            pass
    except psycopg.OperationalError as exc:
        if name != "haven_accounts" or "does not exist" not in str(exc):
            raise
        with psycopg.connect(dbname="postgres", autocommit=True, **options) as conn:
            conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    return dict(ENGINE="django.db.backends.postgresql", NAME=name,
                **{key.upper(): value for key, value in options.items()})


settings.configure(
    SESSION_COOKIE_SECURE=bool(HOST), CSRF_COOKIE_SECURE=bool(HOST),
    SECURE_PROXY_SSL_HEADER=("HTTP_X_FORWARDED_PROTO", "https") if HOST else None,
    SECURE_SSL_REDIRECT=bool(HOST),
    SECRET_KEY=os.environ["DJANGO_SECRET_KEY"] if HOST else secrets.token_urlsafe(64), ROOT_URLCONF=__name__,
    ALLOWED_HOSTS=[HOST] if HOST else ["localhost", "127.0.0.1", "testserver"],
    DATABASES={"default": database()},
    INSTALLED_APPS=["django.contrib." + app for app in ("contenttypes", "auth", "sessions")],
    MIDDLEWARE=["django.middleware." + item for item in ("security.SecurityMiddleware",
        "clickjacking.XFrameOptionsMiddleware")] + ["django.contrib.sessions.middleware.SessionMiddleware",
        "django.middleware.csrf.CsrfViewMiddleware", "django.contrib.auth.middleware.AuthenticationMiddleware"],
    TEMPLATES=[dict(BACKEND="django.template.backends.django.DjangoTemplates", DIRS=[ROOT])],
    AUTH_PASSWORD_VALIDATORS=[dict(NAME="django.contrib.auth.password_validation." + check)
        for check in ("MinimumLengthValidator", "CommonPasswordValidator", "NumericPasswordValidator")],
)
django.setup()

from django import forms
from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.urls import path
from django.views.decorators.http import require_POST
from django.views.decorators.cache import never_cache


class Registration(UserCreationForm):
    first_name = forms.CharField(label="First name", max_length=150)
    username = forms.EmailField(label="Email", max_length=150)

    class Meta:
        model = User
        fields = ["first_name", "username"]

    def clean_username(self):
        email = self.cleaned_data["username"].lower()
        if User.objects.filter(username=email).exists():
            raise forms.ValidationError("This email is registered. Please sign in.")
        return email


@never_cache
def account(request, register=False):
    if request.user.is_authenticated:
        return render(request, "page.html", {"member": request.user})
    data = request.POST.copy() if request.method == "POST" else None
    if data is not None:
        data["username"] = data.get("username", "").strip().lower()
    form = Registration(data) if register else AuthenticationForm(request, data=data)
    if form.is_valid():
        if register:
            try:
                with transaction.atomic():
                    user = form.save(commit=False)
                    user.email = user.username
                    user.save()
            except IntegrityError:
                form.add_error("username", "This email is registered. Please sign in.")
            else:
                login(request, user)
                return redirect("/")
        else:
            login(request, form.get_user())
            return redirect("/")
    form.fields["username"].label = "Email"
    form.fields["username"].widget = forms.EmailInput(attrs={"autocomplete": "email"})
    for key, field in form.fields.items():
        field.widget.attrs["placeholder"] = dict(first_name="Your first name", username="you@example.com",
            password="Your password", password1="At least 8 characters", password2="Repeat your password")[key]
    return render(request, "page.html", {"form": form, "register": register})


@require_POST
def signout(request):
    logout(request)
    return redirect("/")


urlpatterns = [path("", account), path("register/", account, {"register": True}), path("logout/", signout)]

if __name__ == "__main__":
    call_command("migrate", interactive=False, verbosity=0)
    if sys.argv[1:] == ["--migrate"]:
        print("Migrations complete")
    elif sys.argv[1:] == ["--test"]:
        from django.test import Client
        client = Client(enforce_csrf_checks=True)
        def post(url, **fields):
            return client.post(url, dict(fields, csrfmiddlewaretoken=client.cookies["csrftoken"].value), follow=True)
        assert client.get("/register/").status_code == 200
        email, password = "Sangram@example.com", secrets.token_urlsafe(16)
        fields = dict(first_name="Sangram", username=email, password1=password, password2=password)
        assert b"Welcome Sangram" in post("/register/", **fields).content
        assert b"Sign in" in post("/logout/").content
        assert b"registered" in post("/register/", **fields).content
        assert b"Welcome Sangram" not in post("/", username=email, password="wrong").content
        assert b"Welcome Sangram" in post("/", username=email.lower(), password=password).content
        print("Account tests passed")
    else:
        import webbrowser
        from threading import Timer
        print("Open http://127.0.0.1:8000")
        Timer(2, webbrowser.open, args=("http://127.0.0.1:8000",)).start()
        call_command("runserver", "127.0.0.1:8000", use_reloader=False)
