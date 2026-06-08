"""
Thin facade over the Google integrations so service code has a single
import surface for inbox + calendar operations.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from ..config import settings
from ..models import Email, LeaveRequest
from . import calendar_google, email_gmail


def fetch_new_emails(db: Session) -> list[Email]:
    return email_gmail.fetch_new(db)


def create_calendar_event(leave: LeaveRequest) -> str:
    return calendar_google.create_event(leave, settings.company_name)


def delete_calendar_event(event_id: str) -> None:
    calendar_google.delete_event(event_id)
