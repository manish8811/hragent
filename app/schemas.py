from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class EmployeeIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    email: EmailStr


class EmployeeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    active: bool
    created_at: datetime


class LeaveCreateIn(BaseModel):
    employee_id: int
    leave_type: str = Field(min_length=1, max_length=40)
    start_date: date
    end_date: date
    reason: str = Field(default="", max_length=500)
    source_email_id: int | None = None
    force: bool = False


class EmailOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    from_name: str
    from_addr: str
    subject: str
    body: str
    received_at: datetime
    processed: bool
    status: str


class LeaveRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    employee_name: str
    employee_email: str
    leave_type: str
    start_date: date
    end_date: date
    days: int
    reason: str
    created_at: datetime
    decided_by: str | None
    calendar_event_id: str | None
    source_email_id: int | None
