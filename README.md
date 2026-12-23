# Haven login demo
Django and PostgreSQL demo with public registration. Use fictional data only.
No employee approval, email verification, password recovery or login throttling is included.
Do not use as an employee access system.

## Local
Use Python 3.12 and run `python -m pip install -r requirements.txt`.
Run `python app.py --test` with in-memory SQLite. For local browsing use
`python app.py` with local PostgreSQL installed and running. Start-Haven.cmd is Windows only.

## Render
Create Render Postgres and a Python web service in the same region.
Set DATABASE_URL to the internal connection URL, DJANGO_SECRET_KEY to a unique random secret,
and PYTHON_VERSION to 3.12.10 or a newer supported 3.12 patch.
Render supplies RENDER_EXTERNAL_HOSTNAME. Use the default Render URL.
Build with `pip install -r requirements.txt`.
Start with `python app.py --migrate && gunicorn wsgi:application --bind 0.0.0.0:$PORT`.
Use one instance for this demo. Set auto-deploy to After CI Checks Pass on main.
Never commit secrets. CI uses a disposable database.
