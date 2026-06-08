"""
Gmail inbox adapter.

Polls the configured label for unread messages whose subject mentions leave,
persists them into the local Email table, then marks them as read in Gmail.
"""
from __future__ import annotations

import base64
from datetime import datetime
from email.utils import parseaddr

from sqlalchemy.orm import Session

from ..config import settings
from ..models import Email, Employee
from .google_oauth import gmail_service


def _extract_body(payload: dict) -> str:
    if payload.get("body", {}).get("data"):
        return base64.urlsafe_b64decode(payload["body"]["data"]).decode("utf-8", errors="replace")
    for part in payload.get("parts", []):
        if part.get("mimeType") == "text/plain" and part.get("body", {}).get("data"):
            return base64.urlsafe_b64decode(part["body"]["data"]).decode("utf-8", errors="replace")
    for part in payload.get("parts", []):
        sub = _extract_body(part)
        if sub:
            return sub
    return ""


def fetch_new(db: Session) -> list[Email]:
    # Only fetch from active employees on the roster. No employees → nothing to fetch.
    employee_emails = [
        e for (e,) in db.query(Employee.email).filter(Employee.active.is_(True)).all()
    ]
    if not employee_emails:
        return []

    service = gmail_service()
    from_clause = " OR ".join(f"from:{addr}" for addr in employee_emails)
    query = (
        f"label:{settings.gmail_label} is:unread "
        f"({from_clause}) "
        f"(subject:leave OR subject:OOO OR subject:out OR subject:sick OR subject:vacation)"
    )
    resp = service.users().messages().list(userId="me", q=query, maxResults=20).execute()
    msgs = resp.get("messages", [])

    fetched: list[Email] = []
    for ref in msgs:
        msg = service.users().messages().get(userId="me", id=ref["id"], format="full").execute()
        headers = {h["name"].lower(): h["value"] for h in msg["payload"].get("headers", [])}
        name, addr = parseaddr(headers.get("from", ""))
        subject = headers.get("subject", "(no subject)")
        body = _extract_body(msg["payload"])

        email = Email(
            from_name=name or addr.split("@")[0],
            from_addr=addr,
            subject=subject,
            body=body,
            received_at=datetime.utcnow(),
        )
        db.add(email)
        fetched.append(email)

        service.users().messages().modify(
            userId="me", id=ref["id"], body={"removeLabelIds": ["UNREAD"]}
        ).execute()

    db.commit()
    for e in fetched:
        db.refresh(e)
    return fetched
