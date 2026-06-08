from __future__ import annotations

import logging
from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import and_, func
from sqlalchemy.orm import Session

from ..integrations import dispatcher
from ..models import Email, Employee, LeaveRequest

log = logging.getLogger(__name__)


def _find_overlap(db: Session, employee: Employee, start_date, end_date) -> LeaveRequest | None:
    return (
        db.query(LeaveRequest)
        .filter(
            and_(
                func.lower(LeaveRequest.employee_email) == employee.email.lower(),
                LeaveRequest.start_date <= end_date,
                LeaveRequest.end_date >= start_date,
            )
        )
        .order_by(LeaveRequest.start_date.asc())
        .first()
    )


def create_manual(
    db: Session,
    *,
    employee: Employee,
    decided_by: str,
    leave_type: str,
    start_date,
    end_date,
    reason: str = "",
    source_email_id: int | None = None,
    force: bool = False,
) -> LeaveRequest:
    """Admin-initiated leave. A leave only has one state — logged — and a
    Google Calendar event is created in the same call.

    Refuses to create a leave that overlaps an existing one for the same
    employee unless `force=True` — gives the admin a chance to confirm.
    """
    if end_date < start_date:
        raise HTTPException(400, "end_date must be on or after start_date.")

    if not force:
        existing = _find_overlap(db, employee, start_date, end_date)
        if existing is not None:
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "overlap",
                    "message": (
                        f"{employee.name} already has a {existing.leave_type} leave "
                        f"from {existing.start_date.isoformat()} to "
                        f"{existing.end_date.isoformat()}."
                    ),
                    "existing": {
                        "id": existing.id,
                        "leave_type": existing.leave_type,
                        "start_date": existing.start_date.isoformat(),
                        "end_date": existing.end_date.isoformat(),
                    },
                },
            )

    source_email: Email | None = None
    if source_email_id is not None:
        source_email = db.get(Email, source_email_id)
        if source_email is None:
            raise HTTPException(404, "Source email not found.")
        if source_email.leave_request is not None:
            raise HTTPException(
                409,
                f"Email already linked to leave request #{source_email.leave_request.id}.",
            )

    leave = LeaveRequest(
        employee_name=employee.name,
        employee_email=employee.email,
        leave_type=leave_type.strip(),
        start_date=start_date,
        end_date=end_date,
        reason=reason.strip() if reason else "",
        decided_by=decided_by,
        source_email_id=source_email.id if source_email else None,
    )
    db.add(leave)
    if source_email is not None:
        source_email.processed = True
    db.commit()
    db.refresh(leave)

    leave.calendar_event_id = dispatcher.create_calendar_event(leave)
    db.commit()
    db.refresh(leave)

    # Outbound notification — DORMANT. Uncomment when ready to send the
    # employee a "your leave was logged" mail. Also requires uncommenting
    # the gmail.send scope in google_oauth.py and re-running OAuth consent.
    # from ..integrations.email_sender_gmail import send_leave_logged_notice
    # try:
    #     send_leave_logged_notice(leave)
    # except Exception:
    #     log.exception("Failed to send leave-logged notice for leave %s", leave.id)

    return leave


def delete_leave(db: Session, leave: LeaveRequest) -> None:
    """Remove a leave's calendar event (best-effort) and delete the row.
    Used to cancel/undo an entry — there is no separate reject path."""
    if leave.calendar_event_id:
        try:
            dispatcher.delete_calendar_event(leave.calendar_event_id)
        except Exception:
            # Calendar deletion failures shouldn't block the cancel.
            log.exception("Failed to delete calendar event for leave %s", leave.id)
    db.delete(leave)
    db.commit()


def reject_email(db: Session, email: Email) -> Email:
    """Inbox 'Reject' action — mark the email as processed without creating
    a leave. The decision to decline is implicit (no leave logged for this
    email); no record of the rejection is stored beyond `processed=True`."""
    if email.leave_request is not None:
        raise HTTPException(
            409, "Cannot reject: a leave has already been created from this email."
        )
    email.processed = True
    db.commit()
    db.refresh(email)

    # Outbound notification — DORMANT. Uncomment when ready to email the
    # sender "your request wasn't recorded". Also requires uncommenting the
    # gmail.send scope in google_oauth.py and re-running OAuth consent.
    # from ..integrations.email_sender_gmail import send_leave_rejected_notice
    # try:
    #     send_leave_rejected_notice(email)
    # except Exception:
    #     log.exception("Failed to send leave-rejected notice for email %s", email.id)

    return email
