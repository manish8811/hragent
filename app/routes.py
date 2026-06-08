from __future__ import annotations

from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import PlainTextResponse, Response
from sqlalchemy import func
from sqlalchemy.orm import Session

from .auth import get_current_user, get_optional_user
from .config import settings
from .db import get_db
from .integrations import dispatcher
from .models import Email, Employee, LeaveRequest
from .schemas import (
    EmailOut,
    EmployeeIn,
    EmployeeOut,
    LeaveCreateIn,
    LeaveRequestOut,
)
from .services import employee_service, leave_service, report_service

router = APIRouter()


# ----- Public ---------------------------------------------------------------------

@router.get("/api/config")
def get_config():
    return {
        "app_name": settings.app_name,
        "company_name": settings.company_name,
        "auth_configured": bool(
            settings.google_oidc_client_id and settings.google_oidc_client_secret
        ),
    }


@router.get("/api/me")
def get_me(user: dict | None = Depends(get_optional_user)):
    return {"authenticated": bool(user), "user": user}


# ----- Stats ----------------------------------------------------------------------

@router.get("/api/stats")
def stats(db: Session = Depends(get_db), _user: dict = Depends(get_current_user)):
    today = date.today()
    month_start = today.replace(day=1)

    leaves_this_month = db.query(func.count(LeaveRequest.id)).filter(
        LeaveRequest.created_at >= datetime.combine(month_start, datetime.min.time()),
    ).scalar()
    unprocessed = db.query(func.count(Email.id)).filter(Email.processed.is_(False)).scalar()

    upcoming = (
        db.query(LeaveRequest)
        .filter(LeaveRequest.end_date >= today)
        .order_by(LeaveRequest.start_date.asc())
        .limit(5)
        .all()
    )

    on_leave_today = (
        db.query(LeaveRequest)
        .filter(
            LeaveRequest.start_date <= today,
            LeaveRequest.end_date >= today,
        )
        .order_by(LeaveRequest.employee_name.asc())
        .all()
    )

    return {
        "leaves_this_month": leaves_this_month,
        "unprocessed_emails": unprocessed,
        "upcoming": [LeaveRequestOut.model_validate(u).model_dump(mode="json") for u in upcoming],
        "on_leave_today": [LeaveRequestOut.model_validate(l).model_dump(mode="json") for l in on_leave_today],
    }


# ----- Inbox ---------------------------------------------------------------------

@router.get("/api/emails", response_model=list[EmailOut])
def list_emails(
    processed: bool | None = None,
    db: Session = Depends(get_db),
    _user: dict = Depends(get_current_user),
):
    q = db.query(Email)
    if processed is not None:
        q = q.filter(Email.processed.is_(processed))
    return q.order_by(Email.received_at.desc()).all()


@router.post("/api/emails/fetch")
def fetch_emails(
    db: Session = Depends(get_db),
    _user: dict = Depends(get_current_user),
):
    fetched = dispatcher.fetch_new_emails(db)
    return {"fetched": len(fetched)}


@router.post("/api/emails/{email_id}/reject", response_model=EmailOut)
def reject_email(
    email_id: int,
    db: Session = Depends(get_db),
    _user: dict = Depends(get_current_user),
):
    email = db.get(Email, email_id)
    if not email:
        raise HTTPException(404, "Email not found")
    return leave_service.reject_email(db, email)


# ----- Leave requests ------------------------------------------------------------

@router.post("/api/leaves", response_model=LeaveRequestOut, status_code=201)
def create_manual_leave(
    payload: LeaveCreateIn,
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    employee = employee_service.get_or_404(db, payload.employee_id)
    if not employee.active:
        raise HTTPException(400, "Employee is deactivated.")
    return leave_service.create_manual(
        db,
        employee=employee,
        decided_by=user["email"],
        leave_type=payload.leave_type,
        start_date=payload.start_date,
        end_date=payload.end_date,
        reason=payload.reason,
        source_email_id=payload.source_email_id,
        force=payload.force,
    )


@router.delete("/api/leaves/{leave_id}", status_code=204)
def delete_leave(
    leave_id: int,
    db: Session = Depends(get_db),
    _user: dict = Depends(get_current_user),
):
    leave = db.get(LeaveRequest, leave_id)
    if not leave:
        raise HTTPException(404, "Leave not found")
    leave_service.delete_leave(db, leave)
    return Response(status_code=204)


# ----- Employees ----------------------------------------------------------------

@router.get("/api/employees", response_model=list[EmployeeOut])
def list_employees(
    include_inactive: bool = Query(False),
    db: Session = Depends(get_db),
    _user: dict = Depends(get_current_user),
):
    return employee_service.list_employees(db, include_inactive=include_inactive)


@router.post("/api/employees", response_model=EmployeeOut, status_code=201)
def create_employee(
    payload: EmployeeIn,
    db: Session = Depends(get_db),
    _user: dict = Depends(get_current_user),
):
    return employee_service.create_employee(
        db, name=payload.name, email=payload.email
    )


@router.post("/api/employees/{employee_id}/deactivate", response_model=EmployeeOut)
def deactivate_employee(
    employee_id: int,
    db: Session = Depends(get_db),
    _user: dict = Depends(get_current_user),
):
    return employee_service.deactivate(db, employee_id)


@router.get("/api/employees/{employee_id}/leaves", response_model=list[LeaveRequestOut])
def list_employee_leaves(
    employee_id: int,
    db: Session = Depends(get_db),
    _user: dict = Depends(get_current_user),
):
    employee = employee_service.get_or_404(db, employee_id)
    return (
        db.query(LeaveRequest)
        .filter(func.lower(LeaveRequest.employee_email) == employee.email.lower())
        .order_by(LeaveRequest.created_at.desc())
        .all()
    )


# ----- Reports -------------------------------------------------------------------

@router.get("/api/reports/range")
def range_report(
    start: date = Query(...),
    end: date = Query(...),
    db: Session = Depends(get_db),
    _user: dict = Depends(get_current_user),
):
    if end < start:
        raise HTTPException(400, "end must be on or after start")
    return report_service.range_summary(db, start, end)


@router.get("/api/reports/range.csv", response_class=PlainTextResponse)
def range_report_csv(
    start: date = Query(...),
    end: date = Query(...),
    db: Session = Depends(get_db),
    _user: dict = Depends(get_current_user),
):
    if end < start:
        raise HTTPException(400, "end must be on or after start")
    csv_text = report_service.range_csv(db, start, end)
    filename = f"hragent-{start.isoformat()}_to_{end.isoformat()}.csv"
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
