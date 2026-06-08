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
