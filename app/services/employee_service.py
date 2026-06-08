from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..models import Employee


def list_employees(db: Session, include_inactive: bool = False) -> list[Employee]:
    q = db.query(Employee)
    if not include_inactive:
        q = q.filter(Employee.active.is_(True))
    return q.order_by(Employee.name.asc()).all()


def get_or_404(db: Session, employee_id: int) -> Employee:
    emp = db.get(Employee, employee_id)
    if not emp:
        raise HTTPException(404, "Employee not found")
    return emp


def create_employee(db: Session, *, name: str, email: str) -> Employee:
    email_l = email.strip().lower()
    existing = db.query(Employee).filter(func.lower(Employee.email) == email_l).first()
    if existing:
        if existing.active:
            raise HTTPException(409, f"An employee with email {email_l} already exists.")
        # Re-activate a previously-removed employee. Leave history is preserved
        # through the email link.
        existing.name = name.strip()
        existing.active = True
        db.commit()
        db.refresh(existing)
        return existing
    emp = Employee(name=name.strip(), email=email_l)
    db.add(emp)
    db.commit()
    db.refresh(emp)
    return emp


def deactivate(db: Session, employee_id: int) -> Employee:
    emp = get_or_404(db, employee_id)
    emp.active = False
    db.commit()
    db.refresh(emp)
    return emp
