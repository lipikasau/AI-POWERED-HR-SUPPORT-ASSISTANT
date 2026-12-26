import json
import os
from datetime import datetime, timedelta, timezone
from src.database import db
from src.models.conversation import Conversation, Message
from src.models.document import Document, DocumentChunk
from src.models.ticket import SupportTicket, TicketStatusHistory
from src.models.user import User
from src.services.document_processor import extract_text_from_file, split_text_into_chunks
from src.utils.validators import get_file_extension

DEMO_DOCS_METADATA = [
    ("demo_leave_and_attendance_policy.txt", "Leave & Attendance"),
    ("demo_payroll_and_benefits_guide.txt", "Payroll & Benefits"),
    ("demo_wfh_and_company_rules.txt", "Company Rules & WFH"),
    ("demo_holidays_and_onboarding_handbook.txt", "Holidays & Onboarding"),
    ("demo_hr_policy_summary.pdf", "Documentation"),
]


def seed_database(app) -> None:
    """Populate initial demo users, clearly labeled sample HR policy docs, and sample records."""
    if not app.config.get("SEED_DEMO_DATA", True):
        return

    # 1. Seed demo accounts
    employee = User.query.filter_by(email="employee@demo.company.com").first()
    if not employee:
        employee = User(
            name="Aarav Sharma",
            email="employee@demo.company.com",
            role="employee",
            department="Software Engineering",
        )
        employee.set_password("Employee@123")
        db.session.add(employee)

    admin = User.query.filter_by(email="admin@demo.company.com").first()
    if not admin:
        admin = User(
            name="Priya Nair",
            email="admin@demo.company.com",
            role="admin",
            department="Human Resources",
        )
        admin.set_password("Admin@123")
        db.session.add(admin)

    second_emp = User.query.filter_by(email="maya.patel@demo.company.com").first()
    if not second_emp:
        second_emp = User(
            name="Maya Patel",
            email="maya.patel@demo.company.com",
            role="employee",
            department="Product Design",
        )
        second_emp.set_password("Employee@123")
        db.session.add(second_emp)

    db.session.commit()

    # 2. Seed sample HR policy documents (only if DB has no documents yet)
    if Document.query.count() == 0:
        sample_dir = app.config["SAMPLE_DOCS_DIR"]
        for filename, category in DEMO_DOCS_METADATA:
            file_path = os.path.join(sample_dir, filename)
            if not os.path.exists(file_path):
                continue
            file_type = get_file_extension(filename)
            try:
                text = extract_text_from_file(file_path, file_type)
            except Exception:
                continue
            if not text:
                continue

            doc = Document(
                filename=filename,
                stored_filename=None,
                category=category,
                file_type=file_type,
                file_size=os.path.getsize(file_path),
                is_demo=True,
                uploaded_by=admin.id,
                extracted_text=text,
            )
            db.session.add(doc)
            db.session.flush()

            for idx, chunk_text in enumerate(split_text_into_chunks(text)):
                db.session.add(
                    DocumentChunk(
                        document_id=doc.id,
                        chunk_index=idx,
                        content=chunk_text,
                    )
                )
        db.session.commit()

    # 3. Seed sample tickets if none exist
    if SupportTicket.query.count() == 0:
        now = datetime.now(timezone.utc)
        sample_tickets = [
            (
                "HR-DEMO-1001",
                employee.id,
                "Leave",
                "Casual leave balance discrepancy",
                "My employee portal shows 6 casual leaves remaining, but I believe I have taken only 4 days this year. Could HR verify my demo leave ledger?",
                "Medium",
                "Open",
                now - timedelta(days=2),
            ),
            (
                "HR-DEMO-1002",
                employee.id,
                "Payroll",
                "Request for previous month payslip copy",
                "Unable to download last month's sample payslip PDF from the payroll tab. Please share guidance or re-enable access.",
                "High",
                "In Progress",
                now - timedelta(days=5),
            ),
            (
                "HR-DEMO-1003",
                employee.id,
                "Benefits",
                "Dependent addition to health insurance",
                "I would like to add my spouse to the demo family floater medical insurance plan. Which documents are required?",
                "Low",
                "Resolved",
                now - timedelta(days=9),
            ),
            (
                "HR-DEMO-1004",
                second_emp.id,
                "Attendance",
                "Forgot biometric clock-out yesterday",
                "I left at 6:30 PM yesterday after a client review and forgot to clock out. Requesting attendance regularization.",
                "Low",
                "Resolved",
                now - timedelta(days=4),
            ),
        ]
        for number, uid, cat, subj, desc, prio, status, created in sample_tickets:
            ticket = SupportTicket(
                ticket_number=number,
                user_id=uid,
                category=cat,
                subject=subj,
                description=desc,
                priority=prio,
                status=status,
                created_at=created,
                updated_at=created,
            )
            db.session.add(ticket)
            db.session.flush()
            db.session.add(
                TicketStatusHistory(
                    ticket_id=ticket.id,
                    old_status=None,
                    new_status="Open",
                    note="Demo ticket initialized.",
                    changed_by="System",
                    created_at=created,
                )
            )
            if status != "Open":
                db.session.add(
                    TicketStatusHistory(
                        ticket_id=ticket.id,
                        old_status="Open",
                        new_status=status,
                        note=f"Marked as {status} by HR Admin (demo seed).",
                        changed_by=admin.name,
                        created_at=created + timedelta(hours=6),
                    )
                )
        db.session.commit()

    # 4. Seed one demo conversation for the employee dashboard
    if Conversation.query.count() == 0:
        now = datetime.now(timezone.utc)
        conv = Conversation(
            user_id=employee.id,
            title="How many casual leaves can I take?",
            created_at=now - timedelta(days=1),
            updated_at=now - timedelta(days=1),
        )
        db.session.add(conv)
        db.session.flush()
        db.session.add(
            Message(
                conversation_id=conv.id,
                sender="user",
                message="How many casual leaves can I take?",
                provider_name="user",
                is_mock=False,
                created_at=now - timedelta(days=1),
            )
        )
        db.session.add(
            Message(
                conversation_id=conv.id,
                sender="assistant",
                message=(
                    "Based on **demo_leave_and_attendance_policy.txt** *(demo sample policy)*, "
                    "full-time employees receive **12 Casual Leave (CL) days per calendar year** "
                    "(accrued at 1 day per month) in this sample policy document.\n\n"
                    "You can apply for leave through the employee portal at least 2 working days in advance."
                ),
                intent="leave_policy",
                confidence=0.86,
                sources_json=json.dumps(
                    [
                        {
                            "document_id": 1,
                            "filename": "demo_leave_and_attendance_policy.txt",
                            "category": "Leave & Attendance",
                            "is_demo": True,
                            "score": 0.64,
                            "excerpt": "Full-time employees are entitled to 12 Casual Leave (CL) days per calendar year...",
                        }
                    ]
                ),
                needs_escalation=False,
                provider_name="mock",
                is_mock=True,
                created_at=now - timedelta(days=1) + timedelta(seconds=2),
            )
        )
        db.session.commit()
