import hashlib
import logging
from datetime import timedelta
from sqlalchemy import inspect, text
from src.database import db
from src.models.document import Document
from src.models.ticket import SupportTicket

logger = logging.getLogger(__name__)

# Columns added incrementally so existing SQLite databases upgrade cleanly without data loss
COLUMN_MIGRATIONS = {
    "messages": [
        ("feedback", "VARCHAR(20)"),
        ("feedback_comment", "TEXT"),
    ],
    "documents": [
        ("content_hash", "VARCHAR(64)"),
    ],
    "document_chunks": [
        ("embedding_json", "TEXT"),
    ],
    "tickets": [
        ("assigned_to_id", "INTEGER"),
        ("resolved_at", "DATETIME"),
        ("workflow_run_id", "VARCHAR(64)"),
    ],
}


def compute_content_hash(content: str) -> str:
    normalized = " ".join((content or "").split()).encode("utf-8")
    return hashlib.sha256(normalized).hexdigest()


def run_safe_migrations() -> None:
    """Apply additive SQLite column migrations and backfill new metadata fields."""
    inspector = inspect(db.engine)
    existing_tables = set(inspector.get_table_names())

    with db.engine.begin() as conn:
        for table_name, columns in COLUMN_MIGRATIONS.items():
            if table_name not in existing_tables:
                continue
            existing_cols = {col["name"] for col in inspector.get_columns(table_name)}
            for col_name, col_type in columns:
                if col_name not in existing_cols:
                    logger.info("Migrating DB: adding %s.%s (%s)", table_name, col_name, col_type)
                    conn.execute(
                        text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_type}")
                    )

    # Backfill SHA-256 content hashes for existing documents
    docs_missing_hash = Document.query.filter(
        (Document.content_hash.is_(None)) | (Document.content_hash == "")
    ).all()
    if docs_missing_hash:
        for doc in docs_missing_hash:
            doc.content_hash = compute_content_hash(doc.extracted_text)
        db.session.commit()

    # Backfill resolved_at for existing Resolved/Closed tickets so resolution-time charts use real dates
    resolved_missing_ts = SupportTicket.query.filter(
        SupportTicket.status.in_(["Resolved", "Closed"]),
        SupportTicket.resolved_at.is_(None),
    ).all()
    if resolved_missing_ts:
        for t in resolved_missing_ts:
            if t.updated_at and t.created_at and t.updated_at > t.created_at:
                t.resolved_at = t.updated_at
            elif t.created_at:
                t.resolved_at = t.created_at + timedelta(hours=6)
        db.session.commit()
