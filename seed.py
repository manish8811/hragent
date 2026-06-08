"""
Seed the database with sample employees + sample emails so the demo has
something to chew on after a fresh DB (or after a `rm data/hragent.db`).

Run with `python seed.py` from the project root. Idempotent — skips either
group if its table already has rows.

To use this for your *real* roster, edit the EMPLOYEES list below; the seed
runs against whatever is in the list at the time you invoke it.
"""
from datetime import datetime, timedelta

from app.db import SessionLocal, init_db
from app.models import Email, Employee


EMPLOYEES = [
    {"name": "Ojas Patil",    "email": "ojas@attentions.ai"},
    {"name": "Abhishek Gautam",    "email": "abhishek@attentions.ai"},
    {"name": "Aman Shetty",    "email": "aman@attentions.ai"},
    {"name": "Ayush Tiwari",   "email": "ayush.t@attentions.ai"},
    {"name": "Manish Karki", "email": "manish@attentions.ai"},
    {"name": "Parikshit Singh", "email": "parikshit@attentions.ai"},
    {"name": "Pratik Deshmukh", "email": "pratik.deshmukh@attentions.ai"},
    {"name": "Siddharth Sharma", "email": "siddharth@attentions.ai"},
    {"name": "Utkarsh Garg", "email": "utkarsh@attentions.ai"}
]


SAMPLES = [
    {
        "from_name": "Pratik Deshmukh",
        "from_addr": "pratik.deshmukh@attentions.ai",
        "subject": "Vacation leave June 10-14",
        "body": (
            "Hi,\n\nI'd like to request vacation leave from June 10 to June 14. "
            "I'm taking a family trip to the coast. Please let me know if anything is needed.\n\n"
            "Thanks,\nPratik"
        ),
    },
    {
        "from_name": "Abhishek Gautam",
        "from_addr": "abhishek@attentions.ai",
        "subject": "Out sick tomorrow",
        "body": (
            "Hey — I've come down with the flu and won't be able to make it in tomorrow. "
            "Will rest up and aim to be back the day after. Sorry for the late notice.\n\nAbhishek"
        ),
    },
    {
        "from_name": "Aman Shetty",
        "from_addr": "aman@attentions.ai",
        "subject": "Personal leave on June 18",
        "body": (
            "Hi team,\n\nI need to take personal leave on June 18 due to a family matter. "
            "I'll make sure my work is handed off. Thanks for understanding.\n\nAman"
        ),
    },
    {
        "from_name": "Ayush Tiwari",
        "from_addr": "ayush.t@attentions.ai",
        "subject": "OOO from 2026-07-01 through 2026-07-10",
        "body": (
            "Hello,\n\nI'll be on vacation from 2026-07-01 through 2026-07-10. "
            "Booked a long-overdue holiday. Please route urgent items to Abhishek.\n\nBest,\nAyush"
        ),
    },
    {
        "from_name": "Parikshit Singh",
        "from_addr": "parikshit@attentions.ai",
        "subject": "Bereavement leave",
        "body": (
            "Hi,\n\nMy grandmother passed away. I need to travel for the funeral and will be "
            "out from June 20 to June 24. I'll respond to anything urgent in the evenings.\n\nParikshit"
        ),
    },
]


def run() -> None:
    init_db()
    db = SessionLocal()
    try:
        if db.query(Employee).count() == 0:
            for e in EMPLOYEES:
                db.add(Employee(**e))
            db.commit()
            print(f"Seeded {len(EMPLOYEES)} employees.")
        else:
            print("Employees table already populated — skipping employee seed.")

        if db.query(Email).count() == 0:
            now = datetime.utcnow()
            for i, s in enumerate(SAMPLES):
                db.add(Email(received_at=now - timedelta(hours=i), **s))
            db.commit()
            print(f"Seeded {len(SAMPLES)} sample emails.")
        else:
            print("Inbox already has emails — skipping email seed.")
    finally:
        db.close()


if __name__ == "__main__":
    run()
