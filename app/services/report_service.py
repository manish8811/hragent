from __future__ import annotations

import csv
import io
from collections import defaultdict
from datetime import date

from sqlalchemy import and_
from sqlalchemy.orm import Session

from ..models import LeaveRequest


def range_summary(db: Session, start: date, end: date) -> dict:
    """Summarise leave activity that *overlaps* [start, end] (both inclusive)."""
    rows = (
        db.query(LeaveRequest)
        .filter(
            and_(
                LeaveRequest.start_date <= end,
                LeaveRequest.end_date >= start,
            )
        )
        .order_by(LeaveRequest.start_date.asc())
        .all()
    )

    by_type: dict[str, int] = defaultdict(int)
    by_employee: dict[str, int] = defaultdict(int)
    total_days = 0

    leaves_out = []
    for r in rows:
        overlap_start = max(r.start_date, start)
        overlap_end = min(r.end_date, end)
        days = (overlap_end - overlap_start).days + 1
        by_type[r.leave_type] += days
        by_employee[r.employee_name] += days
        total_days += days
        leaves_out.append(
            {
                "id": r.id,
                "employee_name": r.employee_name,
                "employee_email": r.employee_email,
                "leave_type": r.leave_type,
                "start_date": r.start_date.isoformat(),
                "end_date": r.end_date.isoformat(),
                "reason": r.reason,
                "decided_by": r.decided_by,
            }
        )

    return {
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "totals": {
            "leaves": len(leaves_out),
            "days": total_days,
        },
        "by_type": dict(by_type),
        "by_employee": dict(by_employee),
        "leaves": leaves_out,
    }


def range_csv(db: Session, start: date, end: date) -> str:
    summary = range_summary(db, start, end)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["HRagent — Leave Report"])
    w.writerow(["From", summary["start_date"]])
    w.writerow(["To", summary["end_date"]])
    w.writerow([])
    w.writerow(["Totals"])
    for k, v in summary["totals"].items():
        w.writerow([k, v])
    w.writerow([])
    w.writerow(["Days by type"])
    for k, v in summary["by_type"].items():
        w.writerow([k, v])
    w.writerow([])
    w.writerow(["Days by employee"])
    for k, v in summary["by_employee"].items():
        w.writerow([k, v])
    w.writerow([])
    w.writerow(["Detail"])
    w.writerow(["id", "employee_name", "employee_email", "leave_type", "start_date", "end_date", "logged_by", "reason"])
    for r in summary["leaves"]:
        w.writerow(
            [
                r["id"],
                r["employee_name"],
                r["employee_email"],
                r["leave_type"],
                r["start_date"],
                r["end_date"],
                r["decided_by"] or "",
                r["reason"],
            ]
        )
    return buf.getvalue()
