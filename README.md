# Haven

Flask account demo with public registration. Use fictional details and a unique test password.
There is no email verification, recovery, login throttling or employee approval.
Keep the demo separate from employee access systems.

## Windows PowerShell

Use Python 3.12 or 3.13 in the project root. Skip venv creation if already installed.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
if (!(Test-Path .env)) {
    Copy-Item .env.example .env
    $key = python -c "import secrets; print(secrets.token_urlsafe(48))"
    (Get-Content .env).Replace('SECRET_KEY=', "SECRET_KEY=$key") | Set-Content .env -Encoding ascii
}
notepad .env
```

The tests force in-memory SQLite and run revision 0001. No Neon credentials are needed.
If activation is blocked, use .\.venv\Scripts\python.exe in place of python.
Existing shell variables take precedence over .env.

## Connect Neon

1. In the [Neon console](https://console.neon.tech), select your project and a development branch isolated from production.
2. Click Connect and select the intended database and role. Use a role with schema creation rights for migration. Disable pooling for this step.
3. Copy the full PostgreSQL URL into DATABASE_URL in .env. Retain the encoded password, sslmode and any channel_binding parameters. Keep SECRET_KEY random and FLASK_DEBUG=0. Save and close. Never share .env.
4. Confirm the target branch before upgrading. Run these commands only for a development database or an approved production cutover.

```powershell
python -m flask --app app db upgrade
python -m flask --app app db current
python -m flask --app app check-db
```

Expect revision 0001 (head) and “Haven user table is readable.” The probe works on an empty table.
For runtime, replace DATABASE_URL with the pooled URL for the same branch and repeat check-db.
Use a runtime role with table read, insert and update access and sequence usage.
The app selects psycopg 3, preserves URL options, disables automatic prepared statements
and uses NullPool so Neon can manage pooling. Startup never creates a database or runs migrations.

## Existing Django accounts

1. Rehearse on a private Neon branch containing the original auth_user. Before an approved cutover, back up the database, pause old writes and keep public registration closed until import is complete. Run db upgrade as above.
2. Use a trusted operator connection with read access to auth_user in the same database and schema search path. Run the dry run first.

```powershell
python -m flask --app app import-users
```

3. Check the active count. The original username holds the email. Conflicting emails, invalid usernames and unsupported active password hashes stop the import. Resolve conflicts with the account owners before retrying. Disabled rows are skipped, so reserve their addresses separately if they must remain blocked before enabling public signup.
4. Only after approval, run once on the intended target.

```powershell
python -m flask --app app import-users --apply
```

5. Verify an authorized account can sign in and sign out. The importer inserts active accounts in one transaction, leaves original tables intact and rejects collisions on rerun. The original PBKDF2-SHA256 hash is verified on first login and replaced in haven_users with Werkzeug scrypt. Old sessions and admin privileges do not transfer. Avoid downgrading revision 0001 because that removes the new accounts table.

## Start locally

```powershell
.\Start-Haven.cmd
```

Or run `python app.py`. Open http://127.0.0.1:8000 and register a fictional account, sign out and sign back in.
The original SVG and CSS live in templates/page.html. No separate asset build is needed.
The compressed password list and accompanying license come from Django 5.2.20. Django is not installed by requirements.txt.

## Vercel and GitHub

1. After approval, commit the project including migrations, the template, password list and license. Exclude .env. Push to GitHub and check Haven CI, which also exercises a disposable PostgreSQL service.
2. In Vercel select Add New → Project and import the repository. Select the folder containing app.py as root. Use Flask detection and default build settings. Vercel loads app.py's app directly.
3. Before deploying, configure DATABASE_URL (pooled Neon URL), SECRET_KEY (a stable random value unique to that environment) and FLASK_DEBUG (0). Generate a key privately with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Keep system environment variables enabled for VERCEL detection or set HAVEN_ENV=production explicitly. Use separate preview secrets and an isolated preview database.
4. Run the approved migrations and optional account import separately for each environment before sending traffic. Never place these commands in the build or request path.
5. Deploy a preview first. Test registration, welcome, logout and login over HTTPS. Verify persistence after a fresh browser session. Confirm the intended production branch and approve production deployment only after checks pass.
6. Git integration triggers deployments on pushes. Configure branch protection and required CI checks before merging. Redeploy after changing environment variables.

See [Vercel Flask support](https://vercel.com/docs/frameworks/backend/flask) and [Neon connection settings](https://neon.com/docs/connect/connect-from-any-app).
