# HRagent

A small webapp for logging employee leave. One admin, ~10–15 employees, Google Calendar for visibility.

**FastAPI + SQLite + vanilla HTML/JS.** Single-process, no build step, no LLM.

---

## Quick start

```bash
cd HRagent
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Then open <http://127.0.0.1:8000>. You'll need the two OAuth setups below before sign-in or fetching anything works.

Optional: `python seed.py` populates a starter roster + a few mock inbox emails. Edit the `EMPLOYEES` list in `seed.py` to match your real team.

---

## Sign-in (Google OIDC)

1. Google Cloud Console → **APIs & Services → Credentials → Create credentials → OAuth client ID**.
2. Type: **Web application**. Authorized redirect URI: `http://localhost:8000/auth/callback`.
3. In `.env`:

   ```
   GOOGLE_OIDC_CLIENT_ID=...apps.googleusercontent.com
   GOOGLE_OIDC_CLIENT_SECRET=...
   ADMIN_ALLOWLIST=you@yourdomain.com
   SESSION_SECRET=<long random>
   ```

   Generate `SESSION_SECRET` with `python -c "import secrets; print(secrets.token_urlsafe(48))"`.

Only emails in `ADMIN_ALLOWLIST` can sign in. The signed-in user's email is stamped on each leave as the *logged-by* attribution.

---

## Gmail + Google Calendar

One OAuth token covers both. Two scopes: `gmail.modify` (read + mark-read) and `calendar.events` (create/delete events).

1. In the same Google Cloud project, enable **Gmail API** and **Google Calendar API**.
2. **Credentials → Create OAuth 2.0 Client ID** of type **Desktop application**. Save the JSON as `secrets/google_client_secret.json`.
3. In `.env`:

   ```
   COMPANY_NAME=Your Company
   GOOGLE_CALENDAR_ID=primary
   GMAIL_LABEL=INBOX
   GOOGLE_CLIENT_SECRETS=./secrets/google_client_secret.json
   GOOGLE_TOKEN_FILE=./secrets/google_token.json
   ```

The first Google API call opens a browser for consent; the token caches at `GOOGLE_TOKEN_FILE` afterwards. If you change scopes, delete that file and consent again.

The inbox filter pulls unread `INBOX` messages whose subject mentions leave/sick/vacation/OOO **and** whose sender is on the active roster. Adjust the query in `app/integrations/email_gmail.py` if your team uses different phrasing.

---

## Using it

- **Inbox** — *Fetch new emails*, then kebab `⋯` on each row → *Create leave from this email* (prefills the New-leave modal) or *Reject* (dismisses the email, no leave created, no outbound mail).
- **Employees** — add or remove the roster. Kebab → *New leave* logs one manually for that person.
- **Reports** — pick a preset (*This month*, *Last 3 months*, etc.) or *Custom range*. Shows totals, days-by-type, days-by-employee, and a detail list. Kebab on a detail row → *Delete leave* (also removes the calendar event). Download CSV any time.

Every leave is just *logged* — there's no pending/approve/reject workflow. Creating it is the approval; deleting it removes the Google Calendar event in the same call.

---

## Project layout

```
app/
  main.py            FastAPI entry
  config.py          Pydantic settings (.env)
  db.py              SQLAlchemy engine + session
  models.py          Email, Employee, LeaveRequest
  schemas.py         Pydantic DTOs
  routes.py          API endpoints
  auth.py            Google OIDC sign-in
  integrations/
    google_oauth.py        Shared OAuth helper
    dispatcher.py          Gmail + Calendar facade
    email_gmail.py         Gmail inbox fetcher (roster-filtered)
    calendar_google.py     Google Calendar adapter
    email_sender_gmail.py  Outbound notifier (dormant)
  services/          Roster, leave, report logic
static/, templates/  UI
data/                SQLite file
secrets/             OAuth client JSON + cached token
```

Full API reference: `/docs` while the server is running.

---

## Hosting it (switching to Postgres)

The bundled SQLite (`data/hragent.db`) is fine for local single-admin use, but if you put HRagent on a real server you almost certainly want a hosted Postgres instead — SQLite is a file on disk, so it doesn't survive most cloud restarts and can't be backed up by your provider.

The app code doesn't care which one you point it at; SQLAlchemy abstracts both. Steps:

1. **Provision a Postgres database.** Any provider works — Supabase, Neon, Railway, Render, RDS. Grab the connection string.
2. **Install the Postgres driver:**

   ```bash
   pip install 'psycopg[binary]'
   ```

3. **Set `DATABASE_URL` in `.env`** to that connection string in SQLAlchemy form:

   ```
   DATABASE_URL=postgresql+psycopg://user:pass@host:5432/hragent
   ```

4. **Restart the server.** On first boot `init_db()` runs `Base.metadata.create_all()`, which builds the schema on the empty Postgres. Then `python seed.py` to populate the roster.

A few production-only tweaks to make at the same time:

- **HTTPS:** flip `https_only=False` → `True` in `app/main.py`'s `SessionMiddleware` setup once you're behind TLS, so the session cookie is only sent over secure connections.
- **`SESSION_SECRET`:** make sure `.env` has a long random value (`python -c "import secrets; print(secrets.token_urlsafe(48))"`), not the placeholder.
- **OAuth redirect URIs:** add your production URL (e.g. `https://hragent.yourdomain.com/auth/callback`) to the *Authorized redirect URIs* on the Web Application OAuth client in Google Cloud Console.
- **Backups:** the rolling `.bak` / `.bak.prev` files in `app/db.py` are SQLite-only — on Postgres, rely on your provider's automated snapshots / point-in-time recovery.

### Moving existing SQLite data to Postgres

For a tool this small, the easiest path is to re-run `python seed.py` on the hosted side with your real roster in the `EMPLOYEES` list — leaves and emails repopulate organically as you log them. If you need to bring over historical leaves too, dump the SQLite tables (`sqlite3 data/hragent.db .dump > dump.sql`), strip the SQLite-specific syntax, and replay into Postgres. At 10–15 people that's rarely worth it.
