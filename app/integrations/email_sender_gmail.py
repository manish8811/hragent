"""
Gmail outbound adapter — sends a short, neutral notification when a leave is
logged, or when an emailed request is rejected.

DORMANT during testing. Nothing imports this module today. To turn it on:

1. Uncomment "gmail.send" in `app/integrations/google_oauth.py`'s SCOPES.
2. Delete `secrets/google_token.json` so the next API call re-runs OAuth
   consent with the new scope set.
3. Uncomment the `send_leave_logged_notice` / `send_leave_rejected_notice`
   call sites in `app/services/leave_service.py`.

The templates are intentionally neutral ("your leave was logged" / "your
request wasn't recorded") — no "enjoy your time off" pleasantries, since
those read poorly for sick / bereavement leaves.
"""
from __future__ import annotations

import base64
from email.mime.text import MIMEText
from typing import TYPE_CHECKING

from ..config import settings
from .google_oauth import gmail_service

if TYPE_CHECKING:
    from ..models import Email, LeaveRequest


def _send(to: str, subject: str, body: str) -> None:
    msg = MIMEText(body)
    msg["To"] = to
    msg["Subject"] = subject
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    gmail_service().users().messages().send(
        userId="me", body={"raw": raw}
    ).execute()


def send_leave_logged_notice(leave: "LeaveRequest") -> None:
    """Notify the employee that their leave has been recorded."""
    subject = f"Your {leave.leave_type} leave was logged"
    body = (
        f"Hi {leave.employee_name},\n\n"
        f"Your {leave.leave_type} leave from {leave.start_date.isoformat()} "
        f"to {leave.end_date.isoformat()} has been approved.\n\n"
        f"— {settings.company_name}"
    )
    _send(leave.employee_email, subject, body)


def send_leave_rejected_notice(email: "Email", reason: str | None = None) -> None:
    """Notify the sender that their emailed request was not recorded."""
    subject = f"Re: {email.subject}" if email.subject else "Your leave request"
    lines = [
        f"Hi {email.from_name or email.from_addr},",
        "",
        "Your leave request was rejected.",
    ]
    if reason:
        lines += ["", f"Reason: {reason}"]
    lines += ["", f"— {settings.company_name}"]
    _send(email.from_addr, subject, "\n".join(lines))
