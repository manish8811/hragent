from datetime import date, datetime
from enum import Enum

from sqlalchemy import Date, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


class LeaveType(str, Enum):
    SICK = "sick"
    VACATION = "vacation"
    PERSONAL = "personal"
    BEREAVEMENT = "bereavement"
    PARENTAL = "parental"
    OTHER = "other"


class Employee(Base):
    __tablename__ = "employees"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    email: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Email(Base):
    __tablename__ = "emails"

    id: Mapped[int] = mapped_column(primary_key=True)
    from_name: Mapped[str] = mapped_column(String(200))
    from_addr: Mapped[str] = mapped_column(String(200), index=True)
    subject: Mapped[str] = mapped_column(String(500))
    body: Mapped[str] = mapped_column(Text)
    received_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    processed: Mapped[bool] = mapped_column(default=False)

    leave_request: Mapped["LeaveRequest | None"] = relationship(
        back_populates="source_email", uselist=False
    )

    @property
    def status(self) -> str:
        """Derived inbox state — pending (default), processed (linked to a
        leave), or rejected (marked processed without a linked leave)."""
        if not self.processed:
            return "pending"
        return "processed" if self.leave_request is not None else "rejected"


class LeaveRequest(Base):
    __tablename__ = "leave_requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_name: Mapped[str] = mapped_column(String(200))
    employee_email: Mapped[str] = mapped_column(String(200), index=True)
    leave_type: Mapped[str] = mapped_column(String(40))
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    reason: Mapped[str] = mapped_column(Text, default="")

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    # `decided_by` predates the trim that removed the approve/reject workflow.
    # It now records the admin who logged the leave.
    decided_by: Mapped[str | None] = mapped_column(String(200), nullable=True)

    calendar_event_id: Mapped[str | None] = mapped_column(String(200), nullable=True)

    source_email_id: Mapped[int | None] = mapped_column(
        ForeignKey("emails.id"), nullable=True, unique=True
    )
    source_email: Mapped[Email | None] = relationship(back_populates="leave_request")

    @property
    def days(self) -> int:
        return (self.end_date - self.start_date).days + 1
