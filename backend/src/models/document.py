import re
from datetime import datetime, timezone
from src.database import db


def utcnow():
    return datetime.now(timezone.utc)


def _clean_preview(text: str, max_len: int = 240) -> str:
    """Build a substantive preview by skipping demo banner headers and separator lines."""
    if not text:
        return ""
    skip_prefixes = (
        "[demo sample policy]",
        "company name:",
        "company:",
        "category:",
        "document:",
        "section ",
    )
    useful_lines = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if set(line) <= {"=", "-", "_", "*", " "}:
            continue
        lowered = line.lower()
        if any(lowered.startswith(p) for p in skip_prefixes):
            continue
        # Skip pure short numbered heading lines like "1. Casual Leave (CL)" when collecting body copy
        if re.match(r"^\d+\.\s+[A-Za-z0-9 &/()-]{2,48}$", line):
            continue
        useful_lines.append(line.lstrip("-•* ").strip())
        if len(" ".join(useful_lines)) >= max_len + 40:
            break

    joined = " ".join(useful_lines).strip()
    if not joined:
        joined = re.sub(r"\s+", " ", text).strip()
    if len(joined) > max_len:
        return joined[:max_len].rstrip(" ,;:-") + "..."
    return joined


def _extract_headings(text: str, max_items: int = 4) -> list[str]:
    """Extract real section titles present in the uploaded document text."""
    if not text:
        return []
    headings = []
    seen = set()
    for raw in text.splitlines():
        line = raw.strip()
        match_sec = re.match(r"^SECTION\s+\d+:\s*(.+)$", line, re.IGNORECASE)
        match_num = re.match(r"^\d+\.\s+([A-Za-z][A-Za-z0-9 &/()-]{3,42})$", line)
        candidate = None
        if match_sec:
            candidate = match_sec.group(1).strip().title()
        elif match_num:
            candidate = match_num.group(1).strip()
        if candidate:
            key = candidate.lower()
            if key not in seen:
                seen.add(key)
                headings.append(candidate)
        if len(headings) >= max_items:
            break
    return headings


class Document(db.Model):
    __tablename__ = "documents"

    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), nullable=True)
    category = db.Column(db.String(80), nullable=False, default="General", index=True)
    file_type = db.Column(db.String(10), nullable=False, default="txt")
    file_size = db.Column(db.Integer, nullable=False, default=0)
    content_hash = db.Column(db.String(64), nullable=True, index=True)
    is_demo = db.Column(db.Boolean, default=False, nullable=False)
    upload_date = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    uploaded_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    extracted_text = db.Column(db.Text, nullable=False, default="")

    chunks = db.relationship(
        "DocumentChunk",
        back_populates="document",
        cascade="all, delete-orphan",
        order_by="DocumentChunk.chunk_index.asc()",
    )

    def to_dict(self, include_text: bool = False) -> dict:
        data = {
            "id": self.id,
            "filename": self.filename,
            "category": self.category,
            "file_type": self.file_type,
            "file_size": self.file_size,
            "content_hash": self.content_hash,
            "is_demo": bool(self.is_demo),
            "chunk_count": len(self.chunks),
            "word_count": len(self.extracted_text.split()) if self.extracted_text else 0,
            "has_embeddings": any(bool(c.embedding_json) for c in self.chunks),
            "upload_date": self.upload_date.isoformat() if self.upload_date else None,
            "preview": _clean_preview(self.extracted_text, 240),
            "topics": _extract_headings(self.extracted_text, 4),
        }
        if include_text:
            data["extracted_text"] = self.extracted_text
        return data


class DocumentChunk(db.Model):
    __tablename__ = "document_chunks"

    id = db.Column(db.Integer, primary_key=True)
    document_id = db.Column(
        db.Integer, db.ForeignKey("documents.id"), nullable=False, index=True
    )
    chunk_index = db.Column(db.Integer, nullable=False)
    content = db.Column(db.Text, nullable=False)
    embedding_json = db.Column(db.Text, nullable=True)

    document = db.relationship("Document", back_populates="chunks")
