"""
Google Calendar adapter. Token comes from the shared google_oauth helper
(union scopes include calendar.events).
"""
from __future__ import annotations

from datetime import timedelta

from ..config import settings
from ..models import LeaveRequest
from .google_oauth import calendar_service


def create_event(leave: LeaveRequest, company_name: str) -> str:
    service = calendar_service()
    # Google Calendar all-day events use exclusive end dates.
    event = {
        "summary": f"{leave.employee_name} — {leave.leave_type.title()} Leave",
        "description": (
            f"Approved by {leave.decided_by or 'HR'}.\n"
            f"Reason: {leave.reason or 'n/a'}\n"
            f"Tracked by {company_name} HRagent."
        ),
        "start": {"date": leave.start_date.isoformat()},
        "end": {"date": (leave.end_date + timedelta(days=1)).isoformat()},
        "attendees": [{"email": leave.employee_email}],
    }
    result = service.events().insert(calendarId=settings.google_calendar_id, body=event).execute()
    return result["id"]


def delete_event(event_id: str) -> None:
    service = calendar_service()
    service.events().delete(calendarId=settings.google_calendar_id, eventId=event_id).execute()
