"""
Shared Google OAuth helper.

A single installed-app flow obtains and caches credentials for the union of
scopes used across the integrations: reading inbox mail, sending replies,
and writing calendar events. Consent happens once; the token at
GOOGLE_TOKEN_FILE is reused by every adapter.

If a previously-cached token was obtained with a narrower set of scopes,
delete it and the next call here will re-run consent.
"""
from __future__ import annotations

import os

from ..config import settings

SCOPES = [
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/calendar.events",
    # Outbound notifications. Dormant during testing — uncomment together with
    # the call sites in app/services/leave_service.py and delete
    # secrets/google_token.json to force a re-consent with the new scope.
    # "https://www.googleapis.com/auth/gmail.send",
]


def _load_creds():
    from google.oauth2.credentials import Credentials
    if not os.path.exists(settings.google_token_file):
        return None
    return Credentials.from_authorized_user_file(settings.google_token_file, SCOPES)


def _save_creds(creds) -> None:
    os.makedirs(os.path.dirname(settings.google_token_file) or ".", exist_ok=True)
    with open(settings.google_token_file, "w") as f:
        f.write(creds.to_json())


def get_credentials():
    from google.auth.transport.requests import Request
    from google_auth_oauthlib.flow import InstalledAppFlow

    creds = _load_creds()
    if creds and creds.valid:
        return creds
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        _save_creds(creds)
        return creds

    flow = InstalledAppFlow.from_client_secrets_file(settings.google_client_secrets, SCOPES)
    creds = flow.run_local_server(port=0)
    _save_creds(creds)
    return creds


def gmail_service():
    from googleapiclient.discovery import build
    return build("gmail", "v1", credentials=get_credentials(), cache_discovery=False)


def calendar_service():
    from googleapiclient.discovery import build
    return build("calendar", "v3", credentials=get_credentials(), cache_discovery=False)
