"""
Google Sign-In (OIDC).

The user clicks "Sign in with Google" → /auth/login → Google's consent screen
→ /auth/callback with a code → we exchange it for the user's verified email,
check the allowlist, and put a small user dict on the signed session cookie.

The session cookie is managed by Starlette's SessionMiddleware (signed, not
encrypted — fine for a non-secret payload like {email, name, picture}).

This OAuth client is separate from the Gmail/Calendar Desktop client:
- This one is "Web application" type with redirect URI /auth/callback
- The other is "Desktop app" type for the offline server-to-Google access
They live in the same Google Cloud project but are independent credentials.
"""
from __future__ import annotations

from authlib.integrations.starlette_client import OAuth, OAuthError
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from .config import settings

oauth = OAuth()
oauth.register(
    name="google",
    server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
    client_id=settings.google_oidc_client_id,
    client_secret=settings.google_oidc_client_secret,
    client_kwargs={"scope": "openid email profile"},
)


router = APIRouter()


def _oidc_configured() -> bool:
    return bool(settings.google_oidc_client_id and settings.google_oidc_client_secret)


def get_current_user(request: Request) -> dict:
    """FastAPI dependency: 401 if no session, else returns the user dict."""
    user = request.session.get("user")
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return user


def get_optional_user(request: Request) -> dict | None:
    return request.session.get("user")


@router.get("/auth/login")
async def login(request: Request):
    if not _oidc_configured():
        return HTMLResponse(_config_error_html(), status_code=500)
    if request.session.get("user"):
        return RedirectResponse(url="/", status_code=303)
    return await oauth.google.authorize_redirect(request, settings.google_oidc_redirect_uri)


@router.get("/auth/callback", name="auth_callback")
async def callback(request: Request):
    if not _oidc_configured():
        return HTMLResponse(_config_error_html(), status_code=500)
    try:
        token = await oauth.google.authorize_access_token(request)
    except OAuthError as exc:
        # Stale or replayed callback URL (browser back/forward, restored session,
        # bookmarked /auth/callback, second tab): the URL's state token no longer
        # matches what's in the session. Recover instead of dead-ending on the
        # CSRF page — the security check has already done its job by refusing to
        # exchange the stale code.
        if exc.error == "mismatching_state":
            if request.session.get("user"):
                return RedirectResponse(url="/", status_code=303)
            return RedirectResponse(url="/auth/login", status_code=303)
        return HTMLResponse(_error_html("Sign-in failed", str(exc)), status_code=400)

    user_info = token.get("userinfo")
    if not user_info or not user_info.get("email"):
        return HTMLResponse(
            _error_html("Sign-in failed", "Google didn't return a verified email."),
            status_code=400,
        )

    email = user_info["email"].lower()
    if email not in settings.allowlisted_emails:
        return HTMLResponse(
            _error_html(
                "Access denied",
                f"<code>{email}</code> isn't on the HRagent allowlist. "
                f"Ask an admin to add it to <code>ADMIN_ALLOWLIST</code> in <code>.env</code>.",
            ),
            status_code=403,
        )

    request.session["user"] = {
        "email": email,
        "name": user_info.get("name") or email.split("@")[0],
        "picture": user_info.get("picture"),
    }
    return RedirectResponse(url="/", status_code=303)


@router.post("/auth/logout")
async def logout(request: Request, _user: dict = Depends(get_current_user)):
    request.session.clear()
    return {"ok": True}


def _shell(title: str, body: str) -> str:
    return f"""<!doctype html>
<html><head><meta charset="utf-8"><title>{title} — HRagent</title>
<style>
body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;background:#f5f7fb;color:#1a2233;display:grid;place-items:center;min-height:100vh;margin:0;padding:24px}}
.box{{background:#fff;border:1px solid #e4e8f1;border-radius:10px;padding:28px;max-width:460px;box-shadow:0 4px 12px rgba(15,23,42,0.06)}}
h1{{margin:0 0 12px;font-size:20px}}
p{{color:#6b7791;line-height:1.5}}
a{{color:#4f46e5;text-decoration:none}}
code{{background:#f0f3f9;padding:1px 6px;border-radius:4px;font-size:13px}}
</style></head><body><div class="box">{body}<p><a href="/">← Back to HRagent</a></p></div></body></html>"""


def _error_html(title: str, message: str) -> str:
    return _shell(title, f"<h1>{title}</h1><p>{message}</p>")


def _config_error_html() -> str:
    return _shell(
        "Sign-in not configured",
        "<h1>Sign-in not configured</h1>"
        "<p>Set <code>GOOGLE_OIDC_CLIENT_ID</code> and <code>GOOGLE_OIDC_CLIENT_SECRET</code> "
        "in <code>.env</code>, then restart the server.</p>",
    )
