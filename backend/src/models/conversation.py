import json
import re
from datetime import datetime, timezone
from src.database import db


def utcnow():
    return datetime.now(timezone.utc)


def _plain_preview(text: str, max_len: int = 140) -> str:
    if not text:
        return ""
    cleaned = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    cleaned = re.sub(r"\*([^*]+)\*", r"\1", cleaned)
    cleaned = re.sub(r"`([^`]+)`", r"\1", cleaned)
    cleaned = re.sub(r"^\s*#{1,6}\s+", "", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"^\s*[-*•]\s+", "", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) > max_len:
        return cleaned[:max_len].rstrip() + "..."
    return cleaned


class Conversation(db.Model):
    __tablename__ = "conversations"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False, default="New HR Conversation")
    watsonx_session_id = db.Column(db.String(200), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(
        db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    user = db.relationship("User", back_populates="conversations")
    messages = db.relationship(
        "Message",
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="Message.created_at.asc(), Message.id.asc()",
    )

    def to_dict(self, include_messages: bool = False) -> dict:
        data = {
            "id": self.id,
            "user_id": self.user_id,
            "title": self.title,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "message_count": len(self.messages),
            "last_message": _plain_preview(self.messages[-1].message, 140) if self.messages else "",
        }
        if include_messages:
            data["messages"] = [m.to_dict() for m in self.messages]
        return data


class Message(db.Model):
    __tablename__ = "messages"

    id = db.Column(db.Integer, primary_key=True)
    conversation_id = db.Column(
        db.Integer, db.ForeignKey("conversations.id"), nullable=False, index=True
    )
    sender = db.Column(db.String(20), nullable=False)  # "user" | "assistant"
    message = db.Column(db.Text, nullable=False)
    intent = db.Column(db.String(80), nullable=True)
    confidence = db.Column(db.Float, nullable=True)
    sources_json = db.Column(db.Text, nullable=True)
    needs_escalation = db.Column(db.Boolean, default=False, nullable=False)
    provider_name = db.Column(db.String(60), nullable=True)
    is_mock = db.Column(db.Boolean, default=True, nullable=False)
    feedback = db.Column(db.String(20), nullable=True)  # "helpful" | "not_helpful"
    feedback_comment = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    conversation = db.relationship("Conversation", back_populates="messages")

    @property
    def sources(self) -> list:
        if not self.sources_json:
            return []
        try:
            return json.loads(self.sources_json)
        except (ValueError, TypeError):
            return []

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "conversation_id": self.conversation_id,
            "sender": self.sender,
            "message": self.message,
            "intent": self.intent,
            "confidence": self.confidence,
            "sources": self.sources,
            "needs_escalation": bool(self.needs_escalation),
            "provider_name": self.provider_name,
            "is_mock": bool(self.is_mock),
            "feedback": self.feedback,
            "feedback_comment": self.feedback_comment or "",
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
