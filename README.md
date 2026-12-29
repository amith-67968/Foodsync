# FoodSync

FoodSync is a Flask and Supabase PostgreSQL mini-project for coordinating surplus food donations between donors and NGOs. It includes role-based accounts, food listings, request approval, pickup tracking, and an administration area.

## Requirements

- Python 3.10 or newer
- A Supabase project with its PostgreSQL database available
- A terminal in the project folder

## Setup

1. Create and activate a virtual environment:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. Install packages:

   ```powershell
   pip install -r requirements.txt
   ```

3. In the Supabase project dashboard, open the database connection options and copy the PostgreSQL connection URI. Use the Session pooler URI for a local Windows development setup if the direct database endpoint is unreachable from your network. Keep the database password private.

4. Copy `.env.example` to `.env`. Replace `PROJECT_REF`, `REGION` and `YOUR_DATABASE_PASSWORD` with the values from your Supabase connection details, and set a long random `SECRET_KEY`. Keep `sslmode=require` in the connection URI. URL-encode special characters in the password (for example, `@` becomes `%40`). The app accepts Supabase's plain `postgres://` and `postgresql://` prefixes too, and converts them to the psycopg SQLAlchemy driver.

   ```text
   SECRET_KEY=use-a-long-random-secret-here
   DATABASE_URL=postgresql+psycopg://postgres.PROJECT_REF:YOUR_DATABASE_PASSWORD@aws-0-REGION.pooler.supabase.com:5432/postgres?sslmode=require
   ```

5. Create the tables and the first administrator:

   ```powershell
   flask --app run.py shell
   ```

   In the Flask shell, run:

   ```python
   from app import db
   db.create_all()
   exit()
   ```

   Then create an admin account with the hidden password prompt:

   ```powershell
   python create_admin.py
   ```

6. Start the development server:

   ```powershell
   python run.py
   ```

   Open `http://127.0.0.1:5000`. The Flask development server is for local coursework and should not be exposed as a production server.

## Roles and workflows

- Donors register publicly, add/edit/remove eligible listings, and approve or reject incoming requests.
- NGOs register publicly, browse/filter available listings, request quantities, and mark approved requests collected.
- Administrators are provisioned only with `create_admin.py`; the admin area lists users, donations and requests and can activate or deactivate public accounts.
- Request quantities are checked on the server. Donation and request rows are locked during approval on PostgreSQL, preventing concurrent approvals from overselling the available quantity.

## Verify workflows

Run the included SQLite smoke tests. SQLite is used only by the tests; the application connects to Supabase PostgreSQL through `DATABASE_URL`.

```powershell
python -m unittest discover -s tests -v
```

They cover donor listing, NGO request, donor approval, NGO collection, admin monitoring, role access, health response, table initialization, and rejecting an overlarge quantity.

## Deploy on Render

The integrated Flask app is exposed as `app` from the root `run.py` module. Templates remain in `app/templates` and static files in `app/static`. Render must build from the repository root (not the nested `app/` directory); the Blueprint sets `rootDir: .` and its build command checks imports from that location.

The repository includes `render.yaml`. For a manual Render Web Service, use:

- **Build command:** `pip install -r requirements.txt`
- **Start command:** `gunicorn run:app --bind 0.0.0.0:$PORT`
- **Health check path:** `/health`

Render supplies `PORT`; the Gunicorn command binds to that port. Configure these service environment variables:

- `SECRET_KEY` — a long random secret (Render Blueprint generates one from `render.yaml`).
- `DATABASE_URL` — your Supabase PostgreSQL URI using psycopg, for example `postgresql+psycopg://...`, with `sslmode=require`.

After setting those variables, initialize missing tables once with `flask --app run.py init-db`. This command runs `db.create_all()` against the configured Supabase database. It creates missing tables and does not alter existing tables. The `/health` endpoint checks both Flask and a `SELECT 1` database query, returning HTTP 503 if the database cannot be reached.

## Project structure

```text
app/
  authz.py
  models.py
  routes/          auth, donor, ngo, admin blueprints
  static/          CSS and JavaScript
  templates/       shared pages and role workspaces
config.py
create_admin.py
run.py
requirements.txt
```

## Database notes

FoodSync uses Supabase as a hosted PostgreSQL database through SQLAlchemy and psycopg. The Flask server connects directly to PostgreSQL using the server-side `DATABASE_URL`; the Supabase service role key and database password must never be placed in browser JavaScript or committed to source control. The app creates the tables from its SQLAlchemy models through `db.create_all()`. That creates missing tables but does not migrate existing schemas; use a migration tool if you later change deployed models. The main tables are `users`, `donations` and `food_requests`, with foreign keys, check constraints and indexed lookup/status columns.

This project uses Flask-Login and its own hashed user accounts. Supabase Auth is not enabled; user roles and authentication are handled by the Flask backend.

## Safety and security notes

Passwords are stored as Werkzeug hashes. Public registration cannot assign the admin role. Routes check roles and record ownership, and SQL access uses SQLAlchemy. Configure a unique secret in `.env` and keep `.env` out of source control. FoodSync coordinates donations and does not inspect or certify food quality; participants must follow applicable food safety requirements.

## Troubleshooting

- `DATABASE_URL is missing`: create `.env` from `.env.example` and add the Supabase connection URI.
- Connection timeout: use the Session pooler details from the project dashboard and verify outbound access to its host and port.
- Authentication failure: confirm the database password and URI username from the same Supabase connection option; URL-encode special characters in the password.
- `relation does not exist`: run the `db.create_all()` setup command after confirming the connection.
- PowerShell blocks activation: run `py -m venv .venv` and invoke `.\.venv\Scripts\python.exe` and `.\.venv\Scripts\pip.exe` directly, or adjust your local execution policy.
